BENCHMARK_INPUT_PATTERNS = (
    ("random", "Random"),
    ("sorted", "Sorted"),
    ("reverse-sorted", "Reverse-sorted"),
    ("nearly-sorted", "Nearly sorted"),
)

BENCHMARK_INPUT_PATTERN_KEYS = tuple(
    pattern for pattern, _ in BENCHMARK_INPUT_PATTERNS
)
