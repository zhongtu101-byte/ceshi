from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from flask import Flask, flash, g, redirect, render_template, request, session, url_for

from frameworks import get_step_framework
from meetings import DEFAULT_MEETINGS, is_big_y_source_meeting, suggested_project_type
from metrics import calc_improvement
from permissions import can_approve_project, can_view_progress_overview, visible_levels

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "qcc_sixsigma.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = "qcc-sixsigma-secret-key"

PROJECT_TYPES = ["QCC", "SixSigma"]
PROJECT_STATUSES = ["立项", "进行中", "已完成", "已关闭"]
PHASES = ["Define", "Measure", "Analyze", "Improve", "Control", "QCC改善中"]
INDICATOR_DIRECTIONS = ["higher_better", "lower_better"]
INDICATOR_LEVELS = ["public", "internal", "confidential"]
MEETING_TYPES = [
    "strategy_decode",
    "business_review",
    "capacity_review",
    "mbo_ops",
    "weekly_review",
    "special_topic",
    "shift_meeting",
]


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

    users = db.execute("SELECT COUNT(*) AS c FROM users").fetchone()[0]
    if users == 0:
        db.executemany(
            "INSERT INTO users (username, display_name, role) VALUES (?, ?, ?)",
            [
                ("admin", "系统管理员", "admin"),
                ("sponsor", "项目发起人", "sponsor"),
                ("manager", "项目经理", "manager"),
                ("viewer", "访客", "viewer"),
            ],
        )

    meetings = db.execute("SELECT COUNT(*) AS c FROM meetings").fetchone()[0]
    if meetings == 0:
        db.executemany(
            "INSERT INTO meetings (name, meeting_type, frequency, description) VALUES (?, ?, ?, ?)",
            [(m["name"], m["meeting_type"], m["frequency"], m["description"]) for m in DEFAULT_MEETINGS],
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
        user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if user:
            return user

    default_user = db.execute("SELECT * FROM users ORDER BY id LIMIT 1").fetchone()
    session["user_id"] = default_user["id"]
    return default_user


def load_step_entry_map(project_id: int) -> dict[str, dict[str, str]]:
    db = get_db()
    rows = db.execute("SELECT step_key, payload_json FROM project_step_entries WHERE project_id = ?", (project_id,)).fetchall()
    return {row["step_key"]: json.loads(row["payload_json"]) for row in rows}


def is_step_completed(payload: dict[str, str]) -> bool:
    return any(str(v).strip() for v in payload.values()) if payload else False


def build_step_progress(project_id: int, project_type: str) -> list[dict[str, Any]]:
    framework = get_step_framework(project_type)
    entry_map = load_step_entry_map(project_id)
    progress = []
    for index, step in enumerate(framework, start=1):
        payload = entry_map.get(step["key"], {})
        completed = is_step_completed(payload)
        progress.append({"index": index, "step": step, "completed": completed})
    return progress


@app.context_processor
def inject_user_context() -> dict[str, Any]:
    db = get_db()
    current_user = get_current_user()
    users = db.execute("SELECT * FROM users ORDER BY id").fetchall()
    return {
        "current_user": current_user,
        "all_users": users,
        "can_approve": can_approve_project(current_user["role"]),
        "can_view_progress_overview": can_view_progress_overview(current_user["role"]),
    }


@app.route("/switch-user", methods=["POST"])
def switch_user() -> str:
    db = get_db()
    user_id = int(request.form["user_id"])
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user:
        session["user_id"] = user["id"]
        flash(f"已切换为：{user['display_name']} ({user['role']})", "success")
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/")
def dashboard() -> str:
    db = get_db()
    current_user = get_current_user()
    allowed_levels = tuple(visible_levels(current_user["role"]))

    counts = {
        "projects": db.execute("SELECT COUNT(*) AS c FROM projects").fetchone()["c"],
        "indicators": db.execute(
            f"SELECT COUNT(*) AS c FROM indicators WHERE level IN ({','.join('?' * len(allowed_levels))})",
            allowed_levels,
        ).fetchone()["c"],
        "links": db.execute(
            f"SELECT COUNT(*) AS c FROM project_indicators pi JOIN indicators i ON i.id = pi.indicator_id WHERE i.level IN ({','.join('?' * len(allowed_levels))})",
            allowed_levels,
        ).fetchone()["c"],
    }

    projects = db.execute(
        "SELECT p.*, COUNT(pi.id) AS indicator_count FROM projects p LEFT JOIN project_indicators pi ON p.id = pi.project_id GROUP BY p.id ORDER BY p.created_at DESC"
    ).fetchall()

    project_rows = []
    for p in projects:
        rows = db.execute(
            f"SELECT pi.baseline_value, i.current_value, i.direction FROM project_indicators pi JOIN indicators i ON i.id = pi.indicator_id WHERE pi.project_id = ? AND i.level IN ({','.join('?' * len(allowed_levels))})",
            (p["id"], *allowed_levels),
        ).fetchall()
        rates = [calc_improvement(r["direction"], r["baseline_value"], r["current_value"])[1] for r in rows]
        avg_rate = round(sum(rates) / len(rates), 2) if rates else 0

        step_progress = build_step_progress(p["id"], p["project_type"])
        total_steps = len(step_progress)
        done_steps = len([x for x in step_progress if x["completed"]])
        step_percent = round(done_steps * 100 / total_steps, 1) if total_steps else 0

        project_rows.append({"project": p, "avg_rate": avg_rate, "visible_indicator_count": len(rows), "step_percent": step_percent})

    return render_template("dashboard.html", counts=counts, project_rows=project_rows)


@app.route("/projects")
def list_projects() -> str:
    db = get_db()
    rows = db.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
    return render_template("project_list.html", projects=rows)


@app.route("/projects/new", methods=["GET", "POST"])
def create_project() -> str:
    current_user = get_current_user()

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
                current_user["id"],
                int(request.form.get("is_big_y", "0")),
            ),
        )
        db.commit()
        flash("项目创建成功，当前状态为：待审核", "success")
        return redirect(url_for("list_projects"))

    return render_template("project_form.html", project_types=PROJECT_TYPES, statuses=PROJECT_STATUSES, phases=PHASES)


@app.route("/projects/<int:project_id>")
def project_detail(project_id: int) -> str:
    db = get_db()
    current_user = get_current_user()
    allowed_levels = tuple(visible_levels(current_user["role"]))

    project = db.execute(
        "SELECT p.*, u.display_name AS approver_name FROM projects p LEFT JOIN users u ON u.id = p.approved_by WHERE p.id = ?",
        (project_id,),
    ).fetchone()
    if not project:
        flash("项目不存在", "error")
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

    step_progress = build_step_progress(project_id, project["project_type"])
    done_steps = len([x for x in step_progress if x["completed"]])
    progress_percent = round(done_steps * 100 / len(step_progress), 1) if step_progress else 0

    meetings = db.execute("SELECT * FROM meetings ORDER BY created_at DESC").fetchall()
    linked_meetings = db.execute(
        "SELECT pm.*, m.name, m.meeting_type, m.frequency, m.next_date FROM project_meetings pm JOIN meetings m ON m.id=pm.meeting_id WHERE pm.project_id = ? ORDER BY pm.created_at DESC",
        (project_id,),
    ).fetchall()

    return render_template(
        "project_detail.html",
        project=project,
        links=enriched_links,
        indicators=indicators,
        step_progress=step_progress,
        progress_percent=progress_percent,
        meetings=meetings,
        linked_meetings=linked_meetings,
    )


@app.route("/projects/<int:project_id>/meeting-link", methods=["POST"])
def link_meeting(project_id: int) -> str:
    db = get_db()
    meeting_id = int(request.form["meeting_id"])
    relation_type = request.form.get("relation_type", "汇报")
    note = request.form.get("note", "").strip()
    meeting = db.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone()
    if not meeting:
        flash("会议不存在", "error")
        return redirect(url_for("project_detail", project_id=project_id))

    try:
        db.execute(
            "INSERT INTO project_meetings (project_id, meeting_id, relation_type, note) VALUES (?, ?, ?, ?)",
            (project_id, meeting_id, relation_type, note),
        )
    except sqlite3.IntegrityError:
        flash("该项目已关联该会议", "error")
        return redirect(url_for("project_detail", project_id=project_id))

    if is_big_y_source_meeting(meeting["meeting_type"]):
        db.execute("UPDATE projects SET is_big_y = 1 WHERE id = ?", (project_id,))
        flash("该项目已标记为 BIG Y 项目（来源：战略解码会）", "success")

    db.commit()
    suggestion = suggested_project_type(meeting["meeting_type"])
    flash(f"会议关联成功，建议项目推进方法：{suggestion}", "success")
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
            request.form.get("owner", "").strip(),
            request.form.get("next_date") or None,
            request.form.get("description", "").strip(),
        ),
    )
    db.commit()
    flash("会议创建成功", "success")
    return redirect(url_for("list_meetings"))


@app.route("/projects/<int:project_id>/step/<int:step_index>", methods=["GET", "POST"])
def project_step_page(project_id: int, step_index: int) -> str:
    db = get_db()
    current_user = get_current_user()
    project = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not project:
        flash("项目不存在", "error")
        return redirect(url_for("list_projects"))

    framework = get_step_framework(project["project_type"])
    if step_index < 1 or step_index > len(framework):
        flash("步骤序号超出范围", "error")
        return redirect(url_for("project_detail", project_id=project_id))

    step = framework[step_index - 1]
    if request.method == "POST":
        payload = {field["name"]: request.form.get(field["name"], "").strip() for field in step["fields"]}
        db.execute(
            "INSERT INTO project_step_entries (project_id, step_key, payload_json, updated_by) VALUES (?, ?, ?, ?) ON CONFLICT(project_id, step_key) DO UPDATE SET payload_json=excluded.payload_json, updated_by=excluded.updated_by, updated_at=CURRENT_TIMESTAMP",
            (project_id, step["key"], json.dumps(payload, ensure_ascii=False), current_user["id"]),
        )
        db.commit()
        flash("步骤内容已保存", "success")
        if "next" in request.form and step_index < len(framework):
            return redirect(url_for("project_step_page", project_id=project_id, step_index=step_index + 1))

    step_progress = build_step_progress(project_id, project["project_type"])
    entry_map = load_step_entry_map(project_id)
    payload = entry_map.get(step["key"], {})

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
    db = get_db()
    current_user = get_current_user()
    if not can_view_progress_overview(current_user["role"]):
        flash("你没有查看项目进度总览的权限", "error")
        return redirect(url_for("dashboard"))

    projects = db.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
    rows = []
    for p in projects:
        progress = build_step_progress(p["id"], p["project_type"])
        total = len(progress)
        done = len([x for x in progress if x["completed"]])
        percent = round(done * 100 / total, 1) if total else 0
        current_step = next((x["index"] for x in progress if not x["completed"]), total)
        rows.append({"project": p, "done": done, "total": total, "percent": percent, "current_step": current_step})

    return render_template("progress_overview.html", rows=rows)


@app.route("/projects/<int:project_id>/review", methods=["POST"])
def review_project(project_id: int) -> str:
    db = get_db()
    current_user = get_current_user()
    decision = request.form.get("decision")
    note = request.form.get("approval_note", "").strip()
    if not can_approve_project(current_user["role"]):
        flash("当前角色无审核权限", "error")
        return redirect(url_for("project_detail", project_id=project_id))
    if decision not in {"approved", "rejected"}:
        flash("审核动作无效", "error")
        return redirect(url_for("project_detail", project_id=project_id))

    db.execute("UPDATE projects SET approval_status = ?, approved_by = ?, approval_note = ? WHERE id = ?", (decision, current_user["id"], note, project_id))
    db.commit()
    flash("审核结果已更新", "success")
    return redirect(url_for("project_detail", project_id=project_id))


@app.route("/projects/<int:project_id>/link", methods=["POST"])
def link_indicator(project_id: int) -> str:
    db = get_db()
    indicator_id = int(request.form["indicator_id"])
    try:
        db.execute(
            "INSERT INTO project_indicators (project_id, indicator_id, baseline_value, target_value, note) VALUES (?, ?, ?, ?, ?)",
            (
                project_id,
                indicator_id,
                to_float(request.form.get("baseline_value"), 0),
                to_float(request.form.get("target_value"), 0),
                request.form.get("note", "").strip(),
            ),
        )
        db.commit()
        flash("指标关联成功（现状值将自动读取指标体系中的当前值）", "success")
    except sqlite3.IntegrityError:
        flash("该项目已关联过该指标", "error")

    return redirect(url_for("project_detail", project_id=project_id))


@app.route("/indicators")
def list_indicators() -> str:
    db = get_db()
    current_user = get_current_user()
    allowed_levels = tuple(visible_levels(current_user["role"]))
    rows = db.execute(f"SELECT * FROM indicators WHERE level IN ({','.join('?' * len(allowed_levels))}) ORDER BY created_at DESC", allowed_levels).fetchall()
    return render_template("indicator_list.html", indicators=rows)


@app.route("/indicators/<int:indicator_id>/current", methods=["POST"])
def update_indicator_current(indicator_id: int) -> str:
    db = get_db()
    new_value = to_float(request.form.get("current_value"), 0)
    db.execute("UPDATE indicators SET current_value = ? WHERE id = ?", (new_value, indicator_id))
    db.commit()
    flash("指标当前值已更新；关联项目中的现状将同步变化", "success")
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
                request.form.get("calc_method", "").strip(),
            ),
        )
        db.commit()
        flash("指标创建成功", "success")
        return redirect(url_for("list_indicators"))

    return render_template("indicator_form.html", directions=INDICATOR_DIRECTIONS, levels=INDICATOR_LEVELS)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
