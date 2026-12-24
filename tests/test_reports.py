import tempfile
import unittest
from pathlib import Path

from app.core.reports import (
    generate_html_benchmark_report,
    write_html_benchmark_report,
)
from app.core.scoring import (
    get_overall_category_scores,
    sorting_score_points,
)


class ReportTests(unittest.TestCase):
    def test_generates_html_report_with_system_and_results(self):
        report = generate_html_benchmark_report(
            {"cpu_name": "Example CPU", "physical_cores": 8},
            {
                "settings": {"thread_count": 4, "input_pattern": "random"},
                "results": {"Merge Sort (1M)": 10.0},
            },
            sensor_summary={"CPU": "Package: 55 C"},
            environment={"power_plugged": True, "power_plan": "Balanced"},
            category_scores={"CPU": 75.0},
        )
        self.assertIn("Example CPU", report)
        self.assertIn("Merge Sort (1M)", report)
        self.assertIn("Package: 55 C", report)
        self.assertIn("Category Scores (points)", report)
        self.assertIn("75 pts", report)

    def test_report_marks_unrun_category_scores(self):
        report = generate_html_benchmark_report(
            {},
            {},
            category_scores={"GPU": None},
        )
        self.assertIn("Not run", report)

    def test_writes_html_report_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.html"
            write_html_benchmark_report(
                path,
                {"cpu_name": "Example CPU"},
                {"results": {}},
            )
            self.assertTrue(path.is_file())
            self.assertIn("SpeedBench Benchmark Report", path.read_text())


class ScoreTests(unittest.TestCase):
    def test_sorting_score_points_are_derived_from_throughput(self):
        self.assertEqual(sorting_score_points(1000000, 50), 20000)

    def test_sorting_score_points_reject_nonpositive_values(self):
        self.assertIsNone(sorting_score_points(1000000, 0))

    def test_category_scores_have_all_categories(self):
        scores = get_overall_category_scores(
            [{"merge_sort_ms": 10.0}, {"merge_sort_ms": 20.0}],
            [],
            {1000000: {"Merge Sort": 12.0}},
        )
        self.assertEqual(
            set(scores),
            {"CPU", "GPU", "Memory", "Storage", "Network"},
        )
        self.assertEqual(scores["CPU"], 1000000 / 12.0)
        self.assertIsNone(scores["GPU"])

    def test_device_scores_are_open_ended_throughput_points(self):
        scores = get_overall_category_scores(
            [],
            [{
                "device_type": "GPU",
                "metric_one_value": 125.5,
            }],
        )
        self.assertEqual(scores["GPU"], 125500.0)

    def test_cpu_uses_latest_history_run_when_no_current_run(self):
        scores = get_overall_category_scores(
            [
                {
                    "run_id": 2,
                    "dataset_size": 1000000,
                    "merge_sort_ms": 20.0,
                },
                {
                    "run_id": 2,
                    "dataset_size": 10000000,
                    "merge_sort_ms": 100.0,
                },
                {
                    "run_id": 1,
                    "dataset_size": 1000000,
                    "merge_sort_ms": 1.0,
                },
            ],
            [],
        )
        self.assertEqual(scores["CPU"], (50000.0 + 100000.0) / 2)


if __name__ == "__main__":
    unittest.main()
