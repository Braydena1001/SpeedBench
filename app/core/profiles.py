def compare_benchmark_profiles(baseline, current, threshold_percent=5.0,
                               lower_is_better_keys=None):
    lower_is_better_keys = set(lower_is_better_keys or ())
    comparisons = []
    all_keys = sorted(set(baseline) | set(current))
    for key in all_keys:
        baseline_value = baseline.get(key)
        current_value = current.get(key)
        if not isinstance(baseline_value, (int, float)):
            continue
        if not isinstance(current_value, (int, float)):
            comparisons.append({
                "name": key,
                "baseline": baseline_value,
                "current": None,
                "change_percent": None,
                "status": "missing",
            })
            continue
        if baseline_value == 0:
            change_percent = 0.0
        else:
            change_percent = (
                (float(current_value) - float(baseline_value))
                / float(baseline_value)
                * 100.0
            )

        if abs(change_percent) < threshold_percent:
            status = "unchanged"
        elif key in lower_is_better_keys:
            status = "improved" if change_percent < 0 else "regressed"
        else:
            status = "improved" if change_percent > 0 else "regressed"
        comparisons.append({
            "name": key,
            "baseline": float(baseline_value),
            "current": float(current_value),
            "change_percent": float(change_percent),
            "status": status,
        })
    return comparisons


BENCHMARK_PRESETS = {
    "Quick": {
        "warmup_runs": 1,
        "repetitions": 3,
        "thread_count": 1,
    },
    "Standard": {
        "warmup_runs": 2,
        "repetitions": 5,
        "thread_count": 0,
    },
    "Sustained": {
        "warmup_runs": 3,
        "repetitions": 10,
        "thread_count": 0,
    },
}
