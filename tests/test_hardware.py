import unittest

from app.system.hardware import _find_vram_for_gpu


class FindGpuVramTests(unittest.TestCase):
    def test_exact_model_match_wins_over_similar_model(self):
        entries = [
            {"name": "AMD Radeon RX 7900 XT", "vramBytes": 20 * 1024**3},
            {"name": "AMD Radeon RX 7900 XTX", "vramBytes": 24 * 1024**3},
        ]

        self.assertEqual(
            _find_vram_for_gpu("AMD Radeon RX 7900 XTX", entries),
            24 * 1024**3,
        )

    def test_ambiguous_partial_match_returns_no_vram(self):
        entries = [
            {"name": "AMD Radeon RX 7900 XT", "vramBytes": 20 * 1024**3},
            {"name": "AMD Radeon RX 7900 XTX", "vramBytes": 24 * 1024**3},
        ]

        self.assertIsNone(_find_vram_for_gpu("AMD Radeon RX 7900", entries))

    def test_missing_registry_match_returns_no_vram(self):
        self.assertIsNone(_find_vram_for_gpu("AMD Radeon RX 6800", []))


if __name__ == "__main__":
    unittest.main()
