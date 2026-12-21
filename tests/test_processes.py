import unittest
from unittest.mock import patch

import psutil

from app.system.processes import (
    describe_process_memory,
    get_top_processes_by_memory,
)


class FakeProcess:
    def __init__(self, pid, name, memory_bytes=None, error=None):
        self.info = {"pid": pid, "name": name}
        self._memory_bytes = memory_bytes
        self._error = error

    def memory_info(self):
        if self._error:
            raise self._error
        return type("MemoryInfo", (), {"rss": self._memory_bytes})()


class ProcessMemoryTests(unittest.TestCase):
    def test_describes_common_process_roles_and_ram_share(self):
        description, memory_percent, _ = describe_process_memory(
            "C:\\Apps\\Chrome.EXE",
            2 * 1024 ** 3,
            16 * 1024 ** 3,
        )

        self.assertIn("Web browser", description)
        self.assertAlmostEqual(memory_percent, 12.5)

    def test_does_not_claim_to_know_unknown_process_purpose(self):
        description, memory_percent, close_advice = describe_process_memory(
            "unknown.exe",
            1024,
            0,
        )

        self.assertIn("unknown from the process name alone", description)
        self.assertEqual(memory_percent, 0)
        self.assertIn("identify it", close_advice)

    def test_explains_windows_memory_compression(self):
        description, _, close_advice = describe_process_memory(
            "Memory Compression",
            1024,
            4096,
        )

        self.assertIn("keeps some pages compressed in RAM", description)
        self.assertIn("Do not close", close_advice)

    def test_gives_cautious_advice_for_optional_apps_and_runtimes(self):
        _, _, browser_advice = describe_process_memory(
            "chrome.exe",
            1024,
            4096,
        )
        _, _, runtime_advice = describe_process_memory(
            "python.exe",
            1024,
            4096,
        )

        self.assertIn("Optional app", browser_advice)
        self.assertIn("script or job is finished", runtime_advice)

    @patch("app.system.processes.psutil.process_iter")
    def test_returns_largest_processes_first_and_applies_limit(self, process_iter):
        process_iter.return_value = [
            FakeProcess(1, "small", 100),
            FakeProcess(2, "large", 300),
            FakeProcess(3, "medium", 200),
        ]

        processes, inaccessible_count = get_top_processes_by_memory(limit=2)

        self.assertEqual([process["name"] for process in processes], [
            "large",
            "medium",
        ])
        self.assertEqual(inaccessible_count, 0)

    @patch("app.system.processes.psutil.process_iter")
    def test_skips_processes_that_exit_and_counts_access_denied(self, process_iter):
        process_iter.return_value = [
            FakeProcess(1, "visible", 100),
            FakeProcess(2, "protected", error=psutil.AccessDenied()),
            FakeProcess(3, "exited", error=psutil.NoSuchProcess(3)),
        ]

        processes, inaccessible_count = get_top_processes_by_memory()

        self.assertEqual([process["name"] for process in processes], ["visible"])
        self.assertEqual(inaccessible_count, 1)


if __name__ == "__main__":
    unittest.main()
