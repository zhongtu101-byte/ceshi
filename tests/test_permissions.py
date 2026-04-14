from permissions import (
    can_approve_project,
    can_view_all_projects,
    can_view_indicator,
    can_view_progress_overview,
    visible_levels,
)


def test_visible_levels() -> None:
    assert visible_levels("viewer") == {"public"}
    assert visible_levels("manager") == {"public", "internal"}


def test_can_view_indicator() -> None:
    assert can_view_indicator("viewer", "public") is True
    assert can_view_indicator("viewer", "internal") is False
    assert can_view_indicator("admin", "confidential") is True


def test_approve_permission() -> None:
    assert can_approve_project("viewer") is False
    assert can_approve_project("manager") is False
    assert can_approve_project("sponsor") is True
    assert can_approve_project("admin") is True


def test_progress_overview_permission() -> None:
    assert can_view_progress_overview("viewer") is False
    assert can_view_progress_overview("manager") is True
    assert can_view_progress_overview("sponsor") is True
    assert can_view_progress_overview("admin") is True


def test_all_project_visibility_permission() -> None:
    assert can_view_all_projects("viewer") is False
    assert can_view_all_projects("manager") is True
    assert can_view_all_projects("sponsor") is True
    assert can_view_all_projects("admin") is True
