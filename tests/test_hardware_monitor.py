import unittest

from app.system.hardware_monitor import (
    format_temperature,
    format_sensor_value,
    parse_hardware_monitor_line,
    parse_hardware_monitor_sensors,
    take_latest_complete_hardware_monitor_line,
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

    def test_only_cpu_gpu_drive_and_ram_temperatures_are_parsed(self):
        sensors = parse_hardware_monitor_sensors(
            '{"sensors":[{"hardware":"CPU Model","hardwareType":"Cpu","name":"Package","type":"Temperature","value":55,"unit":"°C"},{"hardware":"GPU Model","hardwareType":"GpuNvidia","name":"Core","type":"Temperature","value":60,"unit":"°C"},{"hardware":"NVMe Drive","hardwareType":"Storage","name":"Temperature","type":"Temperature","value":42,"unit":"°C"},{"hardware":"RAM DIMM","hardwareType":"Memory","name":"Temperature","type":"Temperature","value":38,"unit":"°C"},{"hardware":"Nuvoton","hardwareType":"SuperIO","name":"PCIe x1","type":"Temperature","value":80,"unit":"°C"},{"hardware":"CPU Model","hardwareType":"Cpu","name":"Clock","type":"Clock","value":4200,"unit":"MHz"}]}'
        )

        self.assertEqual(
            [sensor["category"] for sensor in sensors],
            ["CPU", "GPU", "Drive", "RAM"],
        )
        self.assertEqual(
            [sensor["name"] for sensor in sensors],
            ["Package", "Core", "Temperature", "Temperature"],
        )

    def test_sensor_values_are_formatted_by_unit(self):
        self.assertEqual(
            format_sensor_value({"value": 4200, "unit": "MHz"}),
            "4200 MHz",
        )

    def test_implausible_temperature_is_unavailable(self):
        sensors = parse_hardware_monitor_sensors(
            '{"sensors":[{"category":"GPU","hardware":"GPU","name":"GPU Temperature","type":"Temperature","value":2505,"unit":"°C"},{"category":"GPU","hardware":"GPU","name":"GPU Idle","type":"Temperature","value":0,"unit":"°C"},{"category":"GPU","hardware":"GPU","name":"GPU Valid","type":"Temperature","value":65,"unit":"°C"}]}'
        )

        self.assertIsNone(sensors[0]["value"])
        self.assertEqual(format_sensor_value(sensors[0]), "Unavailable")
        self.assertIsNone(sensors[1]["value"])
        self.assertEqual(sensors[2]["value"], 65)

    def test_temperature_thresholds_are_not_live_readings(self):
        sensors = parse_hardware_monitor_sensors(
            '{"sensors":[{"category":"RAM","hardware":"Kingston","name":"Thermal Sensor Critical High Limit","type":"Temperature","value":85,"unit":"°C"},{"category":"Drive","hardware":"MSI M482 2TB","name":"Warning Temperature","type":"Temperature","value":82,"unit":"°C"},{"category":"Drive","hardware":"MSI M482 2TB","name":"Critical Temperature","type":"Temperature","value":84,"unit":"°C"},{"category":"RAM","hardware":"Kingston","name":"Temperature Sensor Resolution","type":"Temperature","value":0.25,"unit":"°C"},{"category":"RAM","hardware":"Kingston","name":"Temperature","type":"Temperature","value":42,"unit":"°C"}]}'
        )

        self.assertEqual(len(sensors), 1)
        self.assertEqual(sensors[0]["name"], "Temperature")

    def test_duplicate_sensor_entries_are_removed(self):
        sensors = parse_hardware_monitor_sensors(
            '{"sensors":[{"category":"GPU","hardware":"GPU","name":"GPU Core","type":"Temperature","value":55,"unit":"°C"},{"category":"GPU","hardware":"GPU","name":"GPU Core","type":"Temperature","value":55,"unit":"°C"}]}'
        )

        self.assertEqual(len(sensors), 1)

    def test_latest_complete_sensor_line_is_selected(self):
        self.assertEqual(
            take_latest_complete_hardware_monitor_line(
                "old sample\nlatest sample\npartial"
            ),
            ("latest sample", "partial"),
        )
        self.assertEqual(
            take_latest_complete_hardware_monitor_line("partial"),
            (None, "partial"),
        )


if __name__ == "__main__":
    unittest.main()
