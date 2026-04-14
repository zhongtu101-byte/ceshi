from __future__ import annotations

ROLE_LEVELS = {
    "viewer": {"public"},
    "manager": {"public", "internal"},
    "sponsor": {"public", "internal", "confidential"},
    "admin": {"public", "internal", "confidential"},
}

APPROVER_ROLES = {"sponsor", "admin"}
PROGRESS_OVERVIEW_ROLES = {"sponsor", "admin", "manager"}
ALL_PROJECT_ROLES = {"manager", "sponsor", "admin"}


def visible_levels(role: str) -> set[str]:
    return ROLE_LEVELS.get(role, {"public"})


def can_view_indicator(role: str, level: str) -> bool:
    return level in visible_levels(role)


def can_approve_project(role: str) -> bool:
    return role in APPROVER_ROLES


def can_view_progress_overview(role: str) -> bool:
    return role in PROGRESS_OVERVIEW_ROLES


def can_view_all_projects(role: str) -> bool:
    return role in ALL_PROJECT_ROLES
