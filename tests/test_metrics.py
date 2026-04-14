from metrics import calc_improvement


def test_higher_better_improvement() -> None:
    delta, rate = calc_improvement("higher_better", baseline=80, current=92)
    assert delta == 12
    assert round(rate, 2) == 15.0


def test_lower_better_improvement() -> None:
    delta, rate = calc_improvement("lower_better", baseline=1000, current=700)
    assert delta == 300
    assert round(rate, 2) == 30.0


def test_zero_baseline() -> None:
    delta, rate = calc_improvement("higher_better", baseline=0, current=10)
    assert delta == 10
    assert rate == 0.0
