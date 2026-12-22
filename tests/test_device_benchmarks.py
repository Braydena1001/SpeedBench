import tempfile
import unittest
from pathlib import Path

from app.core.device_benchmarks import (
    run_memory_benchmark,
    run_network_benchmark,
    run_storage_benchmark,
)


class StorageBenchmarkTests(unittest.TestCase):

    def test_temporary_storage_file_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_storage_benchmark(directory, size_mib=16)

            self.assertGreater(result["write_mib_s"], 0)
            self.assertGreater(result["read_mib_s"], 0)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_rejects_test_sizes_outside_safe_range(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "between 16 and 512"):
                run_storage_benchmark(directory, size_mib=1)


class MemoryBenchmarkTests(unittest.TestCase):

    def test_reports_positive_memory_bandwidth(self):
        result = run_memory_benchmark(size_mib=16, repetitions=2)

        self.assertGreater(result["write_mib_s"], 0)
        self.assertGreater(result["copy_mib_s"], 0)
        self.assertGreater(result["read_mib_s"], 0)

    def test_rejects_test_sizes_outside_safe_range(self):
        with self.assertRaisesRegex(ValueError, "between 16 and 1024"):
            run_memory_benchmark(size_mib=1)


class NetworkBenchmarkTests(unittest.TestCase):

    def test_loopback_transfer_reports_positive_throughput(self):
        result = run_network_benchmark(size_mib=1)

        self.assertEqual(result["size_mib"], 1)
        self.assertGreater(result["mbps"], 0)
        self.assertGreater(result["duration_ms"], 0)


if __name__ == "__main__":
    unittest.main()
