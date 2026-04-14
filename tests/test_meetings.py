from meetings import DEFAULT_MEETINGS, is_big_y_source_meeting, suggested_project_type


def test_default_meetings_cover_required_types() -> None:
    meeting_types = {m["meeting_type"] for m in DEFAULT_MEETINGS}
    assert "strategy_decode" in meeting_types
    assert "business_review" in meeting_types
    assert "capacity_review" in meeting_types
    assert "mbo_ops" in meeting_types
    assert "weekly_review" in meeting_types
    assert "special_topic" in meeting_types
    assert "shift_meeting" in meeting_types


def test_strategy_decode_is_big_y_source() -> None:
    assert is_big_y_source_meeting("strategy_decode") is True
    assert is_big_y_source_meeting("weekly_review") is False


def test_project_type_suggestion() -> None:
    assert suggested_project_type("strategy_decode") == "SixSigma"
    assert suggested_project_type("capacity_review") == "QCC"
    assert suggested_project_type("business_review") == "QCC/SixSigma"
