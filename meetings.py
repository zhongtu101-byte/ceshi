from __future__ import annotations

DEFAULT_MEETINGS = [
    {
        "name": "战略解码会",
        "meeting_type": "strategy_decode",
        "frequency": "yearly",
        "description": "年度战略解码，识别BIG Y项目，通常采用六西格玛推进。",
    },
    {
        "name": "经营分析会",
        "meeting_type": "business_review",
        "frequency": "monthly",
        "description": "经营指标复盘与改善项目滚动更新。",
    },
    {
        "name": "产能分析会",
        "meeting_type": "capacity_review",
        "frequency": "monthly",
        "description": "产能瓶颈与交付风险分析，推动效率类项目。",
    },
    {
        "name": "MBO运营会",
        "meeting_type": "mbo_ops",
        "frequency": "monthly",
        "description": "MBO目标达成跟踪，项目与目标对齐。",
    },
    {
        "name": "周例会",
        "meeting_type": "weekly_review",
        "frequency": "weekly",
        "description": "项目周进展、风险和资源协调。",
    },
    {
        "name": "专项会议",
        "meeting_type": "special_topic",
        "frequency": "ad-hoc",
        "description": "针对专题问题快速决策与复盘。",
    },
    {
        "name": "班前会",
        "meeting_type": "shift_meeting",
        "frequency": "daily",
        "description": "班组现场异常与改善动作闭环。",
    },
]


def is_big_y_source_meeting(meeting_type: str) -> bool:
    return meeting_type == "strategy_decode"


def suggested_project_type(meeting_type: str) -> str:
    if meeting_type == "strategy_decode":
        return "SixSigma"
    if meeting_type in {"capacity_review", "weekly_review", "shift_meeting"}:
        return "QCC"
    return "QCC/SixSigma"
