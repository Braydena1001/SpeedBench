import tempfile
import unittest
from pathlib import Path

from app.core.database import SpeedBenchDatabase


class BenchmarkHistoryTransferTests(unittest.TestCase):
    def create_database(self, local_app_data):
        database = SpeedBenchDatabase.__new__(SpeedBenchDatabase)
        database.database_path = Path(local_app_data) / "speedbench.db"
        database.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )
        database.create_tables()
        database.migrate_old_results()
        return database

    def test_export_import_round_trip_is_idempotent(self):
        with tempfile.TemporaryDirectory() as source_dir:
            source = self.create_database(source_dir)
            run_id = source.save_benchmark_run(
                cpu_name="Example CPU",
                results={
                    100000: {
                        "Merge Sort": 15.1,
                        "Quick Sort": 12.2,
                        "Heap Sort": 20.3,
                        "std::sort": 10.4,
                    }
                },
                warmup_runs=2,
                repetitions=3,
                execution_mode="Single-threaded",
                physical_cores=8,
                total_ram_gb=32,
                os_name="Example OS"
            )
            source.set_annotation(run_id, "New BIOS profile")
            exported = source.export_history()

        with tempfile.TemporaryDirectory() as target_dir:
            target = self.create_database(target_dir)

            self.assertEqual(target.import_history(exported), (1, 0))
            self.assertEqual(target.export_history(), exported)
            self.assertEqual(target.import_history(exported), (0, 1))

            leaderboard = target.get_leaderboard(
                "std::sort",
                100000,
                "Single-threaded"
            )
            self.assertEqual(leaderboard[0]["cpu_name"], "Example CPU")
            self.assertEqual(leaderboard[0]["test_count"], 1)

    def test_invalid_export_does_not_import_any_runs(self):
        valid_run = {
            "cpu_name": "Example CPU",
            "benchmark_date": "2026-01-01T12:00:00",
            "warmup_runs": 1,
            "repetitions": 1,
            "execution_mode": "Single-threaded",
            "measurements": [
                {
                    "dataset_size": 100000,
                    "algorithm": "Merge Sort",
                    "time_ms": 10.0,
                }
            ],
        }
        invalid_run = dict(valid_run)
        invalid_run["measurements"] = [
            valid_run["measurements"][0],
            valid_run["measurements"][0],
        ]
        payload = {
            "format": "speedbench-local-results",
            "version": 1,
            "runs": [valid_run, invalid_run],
        }

        with tempfile.TemporaryDirectory() as local_app_data:
            database = self.create_database(local_app_data)

            with self.assertRaisesRegex(ValueError, "duplicate measurements"):
                database.import_history(payload)

            self.assertEqual(database.get_result_count(), 0)

    def test_leaderboard_filters_by_cpu_core_count_and_ram(self):
        with tempfile.TemporaryDirectory() as local_app_data:
            database = self.create_database(local_app_data)
            for cpu_name, cores, ram, time_ms in (
                ("Example CPU A", 4, 8, 20.0),
                ("Example CPU B", 8, 32, 10.0),
            ):
                database.save_benchmark_run(
                    cpu_name=cpu_name,
                    results={100000: {"Merge Sort": time_ms}},
                    physical_cores=cores,
                    total_ram_gb=ram
                )

            results = database.get_leaderboard(
                "Merge Sort",
                100000,
                cpu_query="Example CPU",
                minimum_cores=8,
                minimum_ram_gb=16
            )

        self.assertEqual([item["cpu_name"] for item in results], ["Example CPU B"])

    def test_device_benchmarks_are_persisted(self):
        with tempfile.TemporaryDirectory() as local_app_data:
            database = self.create_database(local_app_data)
            database.save_device_benchmark(
                device_type="Storage",
                device_name="C:\\",
                location="C:\\Bench",
                metric_one_name="Write MiB/s",
                metric_one_value=400.0,
                metric_two_name="Read MiB/s",
                metric_two_value=800.0,
                details="64 MiB temporary file"
            )

            results = database.get_device_benchmarks("Storage")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["metric_one_value"], 400.0)
        self.assertEqual(results[0]["location"], "C:\\Bench")


if __name__ == "__main__":
    unittest.main()
