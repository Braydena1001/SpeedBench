import math


_SORT_METRIC_NAMES = (
    "merge_sort_ms",
    "quick_sort_ms",
    "heap_sort_ms",
    "std_sort_ms",
    "shell_sort_ms",
    "radix_sort_ms",
    "timsort_ms",
)


def _valid_positive_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def sorting_score_points(dataset_size, duration_ms):
    size = _valid_positive_number(dataset_size)
    duration = _valid_positive_number(duration_ms)
    if size is None or duration is None:
        return None
    return size / duration


def _sort_benchmark_points(results):
    points = []
    for dataset_size, algorithms in (results or {}).items():
        if not isinstance(algorithms, dict):
            continue
        for duration_ms in algorithms.values():
            score = sorting_score_points(dataset_size, duration_ms)
            if score is not None:
                points.append(score)
    return sum(points) / len(points) if points else None


def _latest_sort_history(history):
    if not history:
        return []
    latest = history[0]
    run_id = latest.get("run_id")
    if run_id is not None:
        latest_rows = [row for row in history if row.get("run_id") == run_id]
    else:
        latest_rows = [latest]

    results = {}
    for row in latest_rows:
        size = row.get("dataset_size")
        if size is None:
            continue
        results[size] = {
            name: row.get(metric_name)
            for name, metric_name in zip(
                (
                    "Merge Sort",
                    "Quick Sort",
                    "Heap Sort",
                    "std::sort",
                    "Shell Sort",
                    "Radix Sort",
                    "TimSort",
                ),
                _SORT_METRIC_NAMES,
            )
        }
    return results


def _latest_device_points(benchmarks, device_type):
    for benchmark in benchmarks:
        if benchmark.get("device_type") != device_type:
            continue
        metric_value = _valid_positive_number(
            benchmark.get("metric_one_value")
        )
        if metric_value is not None:
            return metric_value * 1000
    return None


def get_overall_category_scores(history, device_benchmarks,
                                latest_sort_results=None):
    cpu_score = _sort_benchmark_points(latest_sort_results)
    if cpu_score is None:
        cpu_score = _sort_benchmark_points(_latest_sort_history(history))
    if cpu_score is None:
        cpu_score = _latest_device_points(device_benchmarks, "CPU")

    return {
        "CPU": cpu_score,
        "GPU": _latest_device_points(device_benchmarks, "GPU"),
        "Memory": _latest_device_points(device_benchmarks, "Memory"),
        "Storage": _latest_device_points(device_benchmarks, "Storage"),
        "Network": _latest_device_points(device_benchmarks, "Network"),
    }
