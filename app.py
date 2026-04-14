from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from flask import Flask, flash, g, redirect, render_template, request, session, url_for

from frameworks import get_step_framework
from meetings import DEFAULT_MEETINGS, is_big_y_source_meeting, suggested_project_type
from metrics import calc_improvement
from permissions import (
    can_approve_project,
    can_view_all_projects,
    can_view_progress_overview,
    visible_levels,
)

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "qcc_sixsigma.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = "qcc-sixsigma-secret-key"

PROJECT_TYPES = ["QCC", "SixSigma"]
PROJECT_STATUSES = ["立项", "进行中", "已完成", "已关闭"]
PHASES = ["Define", "Measure", "Analyze", "Improve", "Control", "QCC改善中"]
INDICATOR_DIRECTIONS = ["higher_better", "lower_better"]
INDICATOR_LEVELS = ["public", "internal", "confidential"]
MEETING_TYPES = [m["meeting_type"] for m in DEFAULT_MEETINGS]


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_: Any) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def init_db() -> None:
    db = sqlite3.connect(DATABASE)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            project_type TEXT NOT NULL,
            owner TEXT NOT NULL,
            phase TEXT NOT NULL,
            status TEXT NOT NULL,
            approval_status TEXT NOT NULL DEFAULT 'pending',
            approved_by INTEGER,
            approval_note TEXT,
            start_date TEXT,
            end_date TEXT,
            baseline_sigma REAL,
            target_sigma REAL,
            description TEXT,
            created_by INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(approved_by) REFERENCES users(id),
            FOREIGN KEY(created_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS indicators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit TEXT NOT NULL,
            direction TEXT NOT NULL,
            level TEXT NOT NULL DEFAULT 'public',
            baseline_value REAL DEFAULT 0,
            target_value REAL DEFAULT 0,
            current_value REAL DEFAULT 0,
            calc_method TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS project_indicators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            indicator_id INTEGER NOT NULL,
            baseline_value REAL DEFAULT 0,
            target_value REAL DEFAULT 0,
            note TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, indicator_id),
            FOREIGN KEY(project_id) REFERENCES projects(id),
            FOREIGN KEY(indicator_id) REFERENCES indicators(id)
        );

        CREATE TABLE IF NOT EXISTS project_step_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            step_key TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            updated_by INTEGER,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, step_key),
            FOREIGN KEY(project_id) REFERENCES projects(id),
            FOREIGN KEY(updated_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS meetings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            meeting_type TEXT NOT NULL,
            frequency TEXT NOT NULL,
            owner TEXT,
            next_date TEXT,
            description TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS project_meetings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            meeting_id INTEGER NOT NULL,
            relation_type TEXT NOT NULL DEFAULT '汇报',
            note TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, meeting_id),
            FOREIGN KEY(project_id) REFERENCES projects(id),
            FOREIGN KEY(meeting_id) REFERENCES meetings(id)
        );
        """
    )

    ensure_column(db, "projects", "is_big_y", "is_big_y INTEGER NOT NULL DEFAULT 0")

    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO users (username, display_name, role) VALUES (?, ?, ?)",
            [
                ("admin", "系统管理员", "admin"),
                ("sponsor", "战略负责人", "sponsor"),
                ("manager", "挤压车间经理", "manager"),
                ("viewer", "改善工程师", "viewer"),
            ],
        )

    if db.execute("SELECT COUNT(*) FROM meetings").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO meetings (name, meeting_type, frequency, description) VALUES (?, ?, ?, ?)",
            [(m["name"], m["meeting_type"], m["frequency"], m["description"]) for m in DEFAULT_MEETINGS],
        )

    if db.execute("SELECT COUNT(*) FROM indicators").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO indicators (name, category, unit, direction, level, baseline_value, target_value, current_value, calc_method) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("挤压报废率", "质量", "%", "lower_better", "public", 2.8, 1.5, 2.1, "报废支数/总挤压支数"),
                ("挤压线OEE", "效率", "%", "higher_better", "internal", 71.0, 80.0, 74.5, "可动率×性能×良率"),
                ("吨材综合能耗", "成本", "kWh/t", "lower_better", "internal", 495, 460, 482, "月度总电耗/产量"),
                ("关键客户投诉率", "交付", "ppm", "lower_better", "confidential", 620, 300, 510, "客诉件数/发货件数"),
            ],
        )

    if db.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
        manager_id = db.execute("SELECT id FROM users WHERE username='manager'").fetchone()[0]
        sponsor_id = db.execute("SELECT id FROM users WHERE username='sponsor'").fetchone()[0]

        db.execute(
            "INSERT INTO projects (name, project_type, owner, phase, status, approval_status, baseline_sigma, target_sigma, description, created_by, is_big_y) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "6063铝型材挤压报废率降低项目",
                "QCC",
                "改善工程师",
                "QCC改善中",
                "进行中",
                "approved",
                3.1,
                3.8,
                "以挤压报废率为核心，聚焦模具寿命和温控稳定性。",
                manager_id,
                0,
            ),
        )
        qcc_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

        db.execute(
            "INSERT INTO projects (name, project_type, owner, phase, status, approval_status, baseline_sigma, target_sigma, description, created_by, is_big_y) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "挤压车间OEE提升BIG Y项目",
                "SixSigma",
                "战略负责人",
                "Define",
                "进行中",
                "pending",
                2.9,
                4.0,
                "由年度战略解码会立项，目标提升OEE并降低单位能耗。",
                sponsor_id,
                1,
            ),
        )
        six_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

        # 项目与指标示例关联
        scrap_id = db.execute("SELECT id FROM indicators WHERE name='挤压报废率'").fetchone()[0]
        oee_id = db.execute("SELECT id FROM indicators WHERE name='挤压线OEE'").fetchone()[0]
        energy_id = db.execute("SELECT id FROM indicators WHERE name='吨材综合能耗'").fetchone()[0]

        db.executemany(
            "INSERT INTO project_indicators (project_id, indicator_id, baseline_value, target_value, note) VALUES (?, ?, ?, ?, ?)",
            [
                (qcc_id, scrap_id, 2.8, 1.5, "QCC课题主指标"),
                (six_id, oee_id, 71.0, 80.0, "BIG Y主指标"),
                (six_id, energy_id, 495.0, 460.0, "协同改善指标"),
            ],
        )

        strategy_meeting = db.execute("SELECT id FROM meetings WHERE meeting_type='strategy_decode'").fetchone()[0]
        weekly_meeting = db.execute("SELECT id FROM meetings WHERE meeting_type='weekly_review'").fetchone()[0]
        db.executemany(
            "INSERT INTO project_meetings (project_id, meeting_id, relation_type, note) VALUES (?, ?, ?, ?)",
            [
                (six_id, strategy_meeting, "来源", "年度战略解码确定BIG Y"),
                (qcc_id, weekly_meeting, "汇报", "周例会持续跟踪"),
            ],
        )

    db.commit()
    db.close()


def to_float(raw: str, default: float = 0.0) -> float:
    try:
        return float(raw)
    except (ValueError, TypeError):
        return default


def get_current_user() -> sqlite3.Row:
    db = get_db()
    user_id = session.get("user_id")
    if user_id:
        u = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if u:
            return u
    u = db.execute("SELECT * FROM users ORDER BY id LIMIT 1").fetchone()
    session["user_id"] = u["id"]
    return u


def get_visible_projects(user: sqlite3.Row) -> list[sqlite3.Row]:
    db = get_db()
    if can_view_all_projects(user["role"]):
        return db.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
    return db.execute("SELECT * FROM projects WHERE created_by = ? ORDER BY created_at DESC", (user["id"],)).fetchall()


def load_step_entry_map(project_id: int) -> dict[str, dict[str, str]]:
    db = get_db()
    rows = db.execute("SELECT step_key, payload_json FROM project_step_entries WHERE project_id = ?", (project_id,)).fetchall()
    return {r["step_key"]: json.loads(r["payload_json"]) for r in rows}


def is_step_completed(payload: dict[str, str]) -> bool:
    return any(str(v).strip() for v in payload.values()) if payload else False


def build_step_progress(project_id: int, project_type: str) -> list[dict[str, Any]]:
    framework = get_step_framework(project_type)
    data = load_step_entry_map(project_id)
    return [
        {
            "index": i,
            "step": step,
            "completed": is_step_completed(data.get(step["key"], {})),
        }
        for i, step in enumerate(framework, start=1)
    ]


@app.context_processor
def inject_user_context() -> dict[str, Any]:
    db = get_db()
    user = get_current_user()
    users = db.execute("SELECT * FROM users ORDER BY id").fetchall()
    return {
        "current_user": user,
        "all_users": users,
        "can_approve": can_approve_project(user["role"]),
        "can_view_progress_overview": can_view_progress_overview(user["role"]),
    }


@app.route("/switch-user", methods=["POST"])
def switch_user() -> str:
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (int(request.form["user_id"]),)).fetchone()
    if user:
        session["user_id"] = user["id"]
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/")
def dashboard() -> str:
    db = get_db()
    user = get_current_user()
    allowed_levels = tuple(visible_levels(user["role"]))
    projects = get_visible_projects(user)

    counts = {
        "projects": len(projects),
        "indicators": db.execute(
            f"SELECT COUNT(*) FROM indicators WHERE level IN ({','.join('?' * len(allowed_levels))})",
            allowed_levels,
        ).fetchone()[0],
    }

    rows = []
    for p in projects:
        metrics = db.execute(
            f"SELECT pi.baseline_value, i.current_value, i.direction FROM project_indicators pi JOIN indicators i ON i.id=pi.indicator_id WHERE pi.project_id=? AND i.level IN ({','.join('?' * len(allowed_levels))})",
            (p["id"], *allowed_levels),
        ).fetchall()
        avg_rate = 0
        if metrics:
            rates = [calc_improvement(m["direction"], m["baseline_value"], m["current_value"])[1] for m in metrics]
            avg_rate = round(sum(rates) / len(rates), 2)
        sp = build_step_progress(p["id"], p["project_type"])
        done = len([x for x in sp if x["completed"]])
        percent = round(done * 100 / len(sp), 1) if sp else 0
        rows.append({"project": p, "avg_rate": avg_rate, "visible_indicator_count": len(metrics), "step_percent": percent})

    return render_template("dashboard.html", counts=counts, project_rows=rows)


@app.route("/projects")
def list_projects() -> str:
    user = get_current_user()
    rows = get_visible_projects(user)
    return render_template("project_list.html", projects=rows, can_view_all=can_view_all_projects(user["role"]))


@app.route("/projects/new", methods=["GET", "POST"])
def create_project() -> str:
    user = get_current_user()
    if request.method == "POST":
        db = get_db()
        db.execute(
            "INSERT INTO projects (name, project_type, owner, phase, status, approval_status, start_date, end_date, baseline_sigma, target_sigma, description, created_by, is_big_y) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?)",
            (
                request.form["name"],
                request.form["project_type"],
                request.form["owner"],
                request.form["phase"],
                request.form["status"],
                request.form.get("start_date") or None,
                request.form.get("end_date") or None,
                to_float(request.form.get("baseline_sigma"), 0),
                to_float(request.form.get("target_sigma"), 0),
                request.form.get("description", "").strip(),
                user["id"],
                int(request.form.get("is_big_y", "0")),
            ),
        )
        db.commit()
        flash("项目创建成功", "success")
        return redirect(url_for("list_projects"))
    return render_template("project_form.html", project_types=PROJECT_TYPES, statuses=PROJECT_STATUSES, phases=PHASES)


def check_project_permission(project: sqlite3.Row, user: sqlite3.Row) -> bool:
    return can_view_all_projects(user["role"]) or project["created_by"] == user["id"]


@app.route("/projects/<int:project_id>")
def project_detail(project_id: int) -> str:
    db = get_db()
    user = get_current_user()
    allowed_levels = tuple(visible_levels(user["role"]))

    project = db.execute(
        "SELECT p.*, u.display_name AS approver_name FROM projects p LEFT JOIN users u ON u.id=p.approved_by WHERE p.id=?",
        (project_id,),
    ).fetchone()
    if not project:
        return redirect(url_for("list_projects"))
    if not check_project_permission(project, user):
        flash("你只能查看自己的项目", "error")
        return redirect(url_for("list_projects"))

    links = db.execute(
        f"SELECT pi.*, i.name AS indicator_name, i.unit, i.direction, i.category, i.level, i.current_value AS indicator_current FROM project_indicators pi JOIN indicators i ON i.id = pi.indicator_id WHERE pi.project_id = ? AND i.level IN ({','.join('?' * len(allowed_levels))}) ORDER BY pi.created_at DESC",
        (project_id, *allowed_levels),
    ).fetchall()
    enriched_links = []
    for row in links:
        delta, rate = calc_improvement(row["direction"], row["baseline_value"], row["indicator_current"])
        enriched_links.append({"raw": row, "delta": round(delta, 4), "rate": round(rate, 2)})

    indicators = db.execute(
        f"SELECT * FROM indicators WHERE level IN ({','.join('?' * len(allowed_levels))}) ORDER BY created_at DESC",
        allowed_levels,
    ).fetchall()
    meetings = db.execute("SELECT * FROM meetings ORDER BY created_at DESC").fetchall()
    linked_meetings = db.execute(
        "SELECT pm.*, m.name, m.meeting_type, m.frequency, m.next_date FROM project_meetings pm JOIN meetings m ON m.id=pm.meeting_id WHERE pm.project_id=? ORDER BY pm.created_at DESC",
        (project_id,),
    ).fetchall()

    step_progress = build_step_progress(project_id, project["project_type"])
    done = len([x for x in step_progress if x["completed"]])
    progress_percent = round(done * 100 / len(step_progress), 1) if step_progress else 0

    return render_template(
        "project_detail.html",
        project=project,
        links=enriched_links,
        indicators=indicators,
        meetings=meetings,
        linked_meetings=linked_meetings,
        step_progress=step_progress,
        progress_percent=progress_percent,
    )


@app.route("/projects/<int:project_id>/meeting-link", methods=["POST"])
def link_meeting(project_id: int) -> str:
    db = get_db()
    meeting_id = int(request.form["meeting_id"])
    relation_type = request.form.get("relation_type", "汇报")
    note = request.form.get("note", "")
    meeting = db.execute("SELECT * FROM meetings WHERE id=?", (meeting_id,)).fetchone()
    if not meeting:
        return redirect(url_for("project_detail", project_id=project_id))

    try:
        db.execute(
            "INSERT INTO project_meetings (project_id, meeting_id, relation_type, note) VALUES (?, ?, ?, ?)",
            (project_id, meeting_id, relation_type, note),
        )
    except sqlite3.IntegrityError:
        flash("该项目已关联该会议", "error")
        return redirect(url_for("project_detail", project_id=project_id))

    if is_big_y_source_meeting(meeting["meeting_type"]) and relation_type == "来源":
        db.execute("UPDATE projects SET is_big_y = 1 WHERE id = ?", (project_id,))
    db.commit()
    flash(f"会议关联成功，建议推进方式：{suggested_project_type(meeting['meeting_type'])}", "success")
    return redirect(url_for("project_detail", project_id=project_id))


@app.route("/meetings")
def list_meetings() -> str:
    db = get_db()
    rows = db.execute("SELECT * FROM meetings ORDER BY created_at DESC").fetchall()
    return render_template("meeting_list.html", meetings=rows, meeting_types=MEETING_TYPES)


@app.route("/meetings/new", methods=["POST"])
def create_meeting() -> str:
    db = get_db()
    db.execute(
        "INSERT INTO meetings (name, meeting_type, frequency, owner, next_date, description) VALUES (?, ?, ?, ?, ?, ?)",
        (
            request.form["name"],
            request.form["meeting_type"],
            request.form["frequency"],
            request.form.get("owner", ""),
            request.form.get("next_date") or None,
            request.form.get("description", ""),
        ),
    )
    db.commit()
    return redirect(url_for("list_meetings"))


@app.route("/projects/<int:project_id>/step/<int:step_index>", methods=["GET", "POST"])
def project_step_page(project_id: int, step_index: int) -> str:
    db = get_db()
    user = get_current_user()
    project = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not project or not check_project_permission(project, user):
        return redirect(url_for("list_projects"))

    framework = get_step_framework(project["project_type"])
    if step_index < 1 or step_index > len(framework):
        return redirect(url_for("project_detail", project_id=project_id))
    step = framework[step_index - 1]

    if request.method == "POST":
        payload = {f["name"]: request.form.get(f["name"], "").strip() for f in step["fields"]}
        db.execute(
            "INSERT INTO project_step_entries (project_id, step_key, payload_json, updated_by) VALUES (?, ?, ?, ?) ON CONFLICT(project_id, step_key) DO UPDATE SET payload_json=excluded.payload_json, updated_by=excluded.updated_by, updated_at=CURRENT_TIMESTAMP",
            (project_id, step["key"], json.dumps(payload, ensure_ascii=False), user["id"]),
        )
        db.commit()
        if "next" in request.form and step_index < len(framework):
            return redirect(url_for("project_step_page", project_id=project_id, step_index=step_index + 1))

    step_progress = build_step_progress(project_id, project["project_type"])
    payload = load_step_entry_map(project_id).get(step["key"], {})
    return render_template(
        "step_page.html",
        project=project,
        step=step,
        step_index=step_index,
        total_steps=len(framework),
        step_progress=step_progress,
        payload=payload,
    )


@app.route("/progress-overview")
def progress_overview() -> str:
    user = get_current_user()
    if not can_view_progress_overview(user["role"]):
        return redirect(url_for("dashboard"))

    projects = get_visible_projects(user) if not can_view_all_projects(user["role"]) else get_db().execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
    rows = []
    for p in projects:
        sp = build_step_progress(p["id"], p["project_type"])
        total = len(sp)
        done = len([x for x in sp if x["completed"]])
        percent = round(done * 100 / total, 1) if total else 0
        current_step = next((x["index"] for x in sp if not x["completed"]), total)
        rows.append({"project": p, "done": done, "total": total, "percent": percent, "current_step": current_step})
    return render_template("progress_overview.html", rows=rows)


@app.route("/projects/<int:project_id>/review", methods=["POST"])
def review_project(project_id: int) -> str:
    user = get_current_user()
    if not can_approve_project(user["role"]):
        return redirect(url_for("project_detail", project_id=project_id))
    decision = request.form.get("decision")
    if decision not in {"approved", "rejected"}:
        return redirect(url_for("project_detail", project_id=project_id))
    db = get_db()
    db.execute(
        "UPDATE projects SET approval_status=?, approved_by=?, approval_note=? WHERE id=?",
        (decision, user["id"], request.form.get("approval_note", ""), project_id),
    )
    db.commit()
    return redirect(url_for("project_detail", project_id=project_id))


@app.route("/projects/<int:project_id>/link", methods=["POST"])
def link_indicator(project_id: int) -> str:
    db = get_db()
    try:
        db.execute(
            "INSERT INTO project_indicators (project_id, indicator_id, baseline_value, target_value, note) VALUES (?, ?, ?, ?, ?)",
            (
                project_id,
                int(request.form["indicator_id"]),
                to_float(request.form.get("baseline_value"), 0),
                to_float(request.form.get("target_value"), 0),
                request.form.get("note", ""),
            ),
        )
        db.commit()
    except sqlite3.IntegrityError:
        pass
    return redirect(url_for("project_detail", project_id=project_id))


@app.route("/indicators")
def list_indicators() -> str:
    db = get_db()
    levels = tuple(visible_levels(get_current_user()["role"]))
    rows = db.execute(f"SELECT * FROM indicators WHERE level IN ({','.join('?' * len(levels))}) ORDER BY created_at DESC", levels).fetchall()
    return render_template("indicator_list.html", indicators=rows)


@app.route("/indicators/<int:indicator_id>/current", methods=["POST"])
def update_indicator_current(indicator_id: int) -> str:
    db = get_db()
    db.execute("UPDATE indicators SET current_value=? WHERE id=?", (to_float(request.form.get("current_value"), 0), indicator_id))
    db.commit()
    return redirect(url_for("list_indicators"))


@app.route("/indicators/new", methods=["GET", "POST"])
def create_indicator() -> str:
    if request.method == "POST":
        db = get_db()
        db.execute(
            "INSERT INTO indicators (name, category, unit, direction, level, baseline_value, target_value, current_value, calc_method) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                request.form["name"],
                request.form["category"],
                request.form["unit"],
                request.form["direction"],
                request.form["level"],
                to_float(request.form.get("baseline_value"), 0),
                to_float(request.form.get("target_value"), 0),
                to_float(request.form.get("current_value"), 0),
                request.form.get("calc_method", ""),
            ),
        )
        db.commit()
        return redirect(url_for("list_indicators"))
    return render_template("indicator_form.html", directions=INDICATOR_DIRECTIONS, levels=INDICATOR_LEVELS)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
