import unittest

from app.core.profiles import (
    BENCHMARK_PRESETS,
    compare_benchmark_profiles,
)


class BenchmarkProfileTests(unittest.TestCase):
    def test_lower_is_better_regression_is_detected(self):
        comparisons = compare_benchmark_profiles(
            {"Sort ms": 10.0, "Bandwidth": 100.0},
            {"Sort ms": 12.0, "Bandwidth": 110.0},
            threshold_percent=5.0,
            lower_is_better_keys={"Sort ms"},
        )
        by_name = {item["name"]: item for item in comparisons}
        self.assertEqual(by_name["Sort ms"]["status"], "regressed")
        self.assertEqual(by_name["Bandwidth"]["status"], "improved")

    def test_small_change_is_unchanged(self):
        comparisons = compare_benchmark_profiles(
            {"Score": 100.0},
            {"Score": 102.0},
            threshold_percent=5.0,
        )
        self.assertEqual(comparisons[0]["status"], "unchanged")

    def test_presets_are_available(self):
        self.assertIn("Quick", BENCHMARK_PRESETS)
        self.assertIn("Standard", BENCHMARK_PRESETS)
        self.assertIn("Sustained", BENCHMARK_PRESETS)


if __name__ == "__main__":
    unittest.main()
