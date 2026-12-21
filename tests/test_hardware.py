import unittest

from app.system.hardware import (
    _find_dxgi_vram_for_gpu,
    _find_vram_for_gpu,
    _normalize_motherboard_serial,
)


class NormalizeMotherboardSerialTests(unittest.TestCase):
    def test_oem_placeholder_is_reported_as_not_programmed(self):
        self.assertEqual(
            _normalize_motherboard_serial("To be filled in by OEM"),
            "Not programmed",
        )

    def test_real_serial_is_preserved_and_trimmed(self):
        self.assertEqual(
            _normalize_motherboard_serial("  MB-12345  "),
            "MB-12345",
        )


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

    def test_single_similar_model_does_not_match(self):
        entries = [
            {"name": "AMD Radeon RX 7900 XT", "vramBytes": 20 * 1024**3},
        ]

        self.assertIsNone(
            _find_vram_for_gpu("AMD Radeon RX 7900 XTX", entries)
        )

    def test_missing_registry_match_returns_no_vram(self):
        self.assertIsNone(_find_vram_for_gpu("AMD Radeon RX 6800", []))

    def test_dxgi_match_uses_pci_device_identity(self):
        entries = [
            {
                "vendorId": 0x1002,
                "deviceId": 0x73BF,
                "subSysId": 0x12341002,
                "vramBytes": 24 * 1024**3,
            },
            {
                "vendorId": 0x1002,
                "deviceId": 0x73BF,
                "subSysId": 0x56781002,
                "vramBytes": 20 * 1024**3,
            },
        ]

        self.assertEqual(
            _find_dxgi_vram_for_gpu(
                r"PCI\VEN_1002&DEV_73BF&SUBSYS_12341002&REV_C1",
                entries,
            ),
            24 * 1024**3,
        )

    def test_dxgi_match_rejects_ambiguous_device_identity(self):
        entries = [
            {
                "vendorId": 0x1002,
                "deviceId": 0x73BF,
                "subSysId": 0x12341002,
                "vramBytes": 24 * 1024**3,
            },
            {
                "vendorId": 0x1002,
                "deviceId": 0x73BF,
                "subSysId": 0x56781002,
                "vramBytes": 20 * 1024**3,
            },
        ]

        self.assertIsNone(
            _find_dxgi_vram_for_gpu(
                r"PCI\VEN_1002&DEV_73BF",
                entries,
            )
        )


if __name__ == "__main__":
    unittest.main()
