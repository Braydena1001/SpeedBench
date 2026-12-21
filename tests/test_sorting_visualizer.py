import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.ui import sorting_visualizer
from app.ui.sorting_visualizer import SortingVisualizer


application = QApplication.instance() or QApplication([])


class OperationRecorder:
    def __init__(self):
        self.operations = []

    def record_operation(
        self,
        values,
        active_indices,
        explanation,
        sorted_indices=None,
        operation_type="write",
    ):
        self.operations.append({
            "values": values.copy(),
            "active_indices": active_indices.copy(),
            "sorted_indices": sorted_indices or [],
            "explanation": explanation,
            "operation_type": operation_type,
        })


class SortingVisualizerAlgorithmTests(unittest.TestCase):
    def test_shell_sort_records_and_sorts(self):
        self.assert_sorts(
            SortingVisualizer.shell_sort,
            [23, -4, 17, 0, 17, 8, -9],
            "Shell Sort",
        )

    def test_radix_sort_handles_negative_values_and_duplicates(self):
        self.assert_sorts(
            SortingVisualizer.radix_sort,
            [170, -45, 75, -90, 802, 24, 2, 66, -45],
            "Radix Sort",
        )

    def test_tim_sort_detects_and_merges_runs(self):
        values = list(range(32)) + list(range(131, 99, -1))
        recorder = self.assert_sorts(
            SortingVisualizer.tim_sort,
            values,
            "TimSort",
        )

        self.assertTrue(any(
            "merging sorted runs" in operation["explanation"]
            for operation in recorder.operations
        ))

    def assert_sorts(self, sorter, values, algorithm_name):
        recorder = OperationRecorder()
        expected = sorted(values)

        sorter(recorder, values)

        self.assertEqual(values, expected)
        self.assertTrue(recorder.operations)
        self.assertTrue(all(
            operation["explanation"].startswith(f"{algorithm_name}:")
            for operation in recorder.operations
        ))
        counts = SortingVisualizer.count_operations(recorder.operations)
        if algorithm_name != "Radix Sort":
            self.assertGreater(counts["comparisons"], 0)
        self.assertGreater(counts["writes"], 0)
        return recorder

    def test_external_trace_counts_comparisons_swaps_and_writes(self):
        counts = SortingVisualizer.count_operations([
            {"type": "C", "index_a": 0, "index_b": 1},
            {"type": "S", "index_a": 1, "index_b": 2},
            {"type": "W", "index_a": 2, "index_b": -1},
            {"type": "S", "index_a": 3, "index_b": 3},
        ])

        self.assertEqual(counts, {
            "comparisons": 1,
            "swaps": 1,
            "writes": 3,
        })

    def test_playback_updates_and_rewinds_visible_operation_counts(self):
        with patch.object(sorting_visualizer, "AUDIO_AVAILABLE", False):
            visualizer = SortingVisualizer()

        visualizer.values = [3, 1, 2]
        visualizer.generate_operations()
        visualizer.update_visualization()

        self.assertIn("Comparisons: 0 /", visualizer.operation_counts_label.text())

        visualizer.step_forward()
        self.assertEqual(
            visualizer.played_operation_counts["comparisons"],
            1,
        )
        self.assertIn("Comparisons: 1 /", visualizer.operation_counts_label.text())

        visualizer.step_backward()
        self.assertEqual(
            visualizer.played_operation_counts,
            visualizer.empty_operation_counts(),
        )
        visualizer.close()


if __name__ == "__main__":
    unittest.main()
