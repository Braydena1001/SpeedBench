import unittest

from app.system.hardware_monitor import (
    format_temperature,
    parse_hardware_monitor_line,
)


class HardwareMonitorTests(unittest.TestCase):
    def test_sensor_line_is_parsed(self):
        sensors = parse_hardware_monitor_line(
            '{"timestamp":"2026-01-01T00:00:00Z","sensors":[{"hardware":"CPU","name":"CPU Package","type":"Temperature","value":55.25,"unit":"°C"},{"hardware":"CPU","name":"CPU Load","type":"Load","value":10,"unit":"%"}]}'
        )

        self.assertEqual(len(sensors), 1)
        self.assertEqual(sensors[0]["name"], "CPU Package")

    def test_invalid_sensor_line_is_rejected(self):
        self.assertIsNone(parse_hardware_monitor_line("not json"))

    def test_zero_temperature_is_not_presented_as_a_reading(self):
        self.assertEqual(
            format_temperature({"value": 0, "unit": "°C"}),
            "Unavailable",
        )

    def test_positive_temperature_is_formatted(self):
        self.assertEqual(
            format_temperature({"value": 55.25, "unit": "°C"}),
            "55.25 °C",
        )


if __name__ == "__main__":
    unittest.main()
