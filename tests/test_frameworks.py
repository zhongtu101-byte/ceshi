from frameworks import SIX_SIGMA_STEPS, QCC_STEPS, get_step_framework


def test_qcc_step_count() -> None:
    assert len(QCC_STEPS) == 10
    assert len(get_step_framework("QCC")) == 10


def test_six_sigma_step_count() -> None:
    assert len(SIX_SIGMA_STEPS) == 5
    assert len(get_step_framework("SixSigma")) == 5


def test_each_step_has_fields_and_tips() -> None:
    for step in QCC_STEPS + SIX_SIGMA_STEPS:
        assert step["fields"]
        for field in step["fields"]:
            assert field["label"]
            assert field["placeholder"]
            assert field["tip"]
