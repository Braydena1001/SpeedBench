import tempfile
import unittest
from pathlib import Path

from app.core.device_benchmarks import (
    run_memory_benchmark,
    run_network_benchmark,
    run_storage_benchmark,
    run_gpu_precision_benchmark,
    run_cpu_workload_benchmark,
)


class StorageBenchmarkTests(unittest.TestCase):

    def test_temporary_storage_file_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_storage_benchmark(
                directory,
                size_mib=16,
                random_io_count=1024,
                queue_depth=2,
            )

            self.assertGreater(result["write_mib_s"], 0)
            self.assertGreater(result["read_mib_s"], 0)
            self.assertGreater(result["random_read_iops"], 0)
            self.assertGreater(result["random_write_iops"], 0)
            self.assertGreaterEqual(result["random_read_latency_p50_ms"], 0)
            self.assertGreaterEqual(result["random_read_latency_p95_ms"], 0)
            self.assertGreaterEqual(result["random_read_latency_p99_ms"], 0)
            self.assertEqual(result["queue_depth"], 2)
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


class CPUWorkloadTests(unittest.TestCase):

    def test_reports_all_cpu_workload_scores(self):
        result = run_cpu_workload_benchmark(
            iterations=100_000,
            thread_count=2,
        )

        self.assertGreater(result["integer_score"], 0)
        self.assertGreater(result["floating_score"], 0)
        self.assertGreater(result["crypto_mib_s"], 0)
        self.assertGreater(result["compression_mib_s"], 0)
        self.assertGreater(result["physics_score"], 0)


class GPUBenchmarkTests(unittest.TestCase):

    def test_rejects_unknown_precision(self):
        class FakeDevice:
            pass

        with self.assertRaisesRegex(ValueError, "FP32, FP16, FP64, or INT32"):
            run_gpu_precision_benchmark(
                FakeDevice(),
                precision="FP8",
            )


if __name__ == "__main__":
    unittest.main()
