
def calc_improvement(direction: str, baseline: float, current: float) -> tuple[float, float]:
    if direction == "higher_better":
        delta = current - baseline
    else:
        delta = baseline - current

    if baseline == 0:
        return delta, 0.0
    rate = delta / abs(baseline) * 100
    return delta, rate
