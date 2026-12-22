import json
import math
import os
from pathlib import Path

MAX_TEMPERATURE_CELSIUS = 150


def get_hardware_monitor_executable():
    project_folder = Path(__file__).resolve().parents[2]
    candidates = [
        project_folder
        / "hardware_monitor"
        / "bin"
        / "Release"
        / "net10.0"
        / "win-x64"
        / "SpeedBenchHardwareMonitor.exe",
        project_folder
        / "hardware_monitor"
        / "bin"
        / "Release"
        / "net10.0"
        / "win-x64"
        / "publish"
        / "SpeedBenchHardwareMonitor.exe",
        project_folder
        / "hardware_monitor"
        / "bin"
        / "Release"
        / "net10.0"
        / "SpeedBenchHardwareMonitor.exe",
        project_folder
        / "hardware_monitor"
        / "bin"
        / "Release"
        / "net10.0"
        / "win-x64"
        / "SpeedBenchHardwareMonitor.exe",
    ]

    bundled_executable = (
        Path(os.environ.get("_MEIPASS", project_folder))
        / "hardware_monitor"
        / "SpeedBenchHardwareMonitor.exe"
    )
    candidates.insert(0, bundled_executable)

    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def parse_hardware_monitor_line(line):
    try:
        payload = json.loads(line)
    except (json.JSONDecodeError, TypeError):
        return None

    sensors = payload.get("sensors")
    if not isinstance(sensors, list):
        return None
    return [
        sensor
        for sensor in sensors
        if isinstance(sensor, dict)
        and sensor.get("type") == "Temperature"
    ]


def parse_hardware_monitor_sensors(line):
    try:
        payload = json.loads(line)
    except (json.JSONDecodeError, TypeError):
        return None

    sensors = payload.get("sensors")
    if not isinstance(sensors, list):
        return None
    parsed_sensors = []
    seen_sensor_keys = set()
    for sensor in sensors:
        if not isinstance(sensor, dict) or sensor.get("type") != "Temperature":
            continue

        category = sensor.get("category")
        if category not in {"CPU", "GPU", "Drive", "RAM"}:
            hardware_type = sensor.get("hardwareType")
            category = {
                "Cpu": "CPU",
                "GpuAmd": "GPU",
                "GpuNvidia": "GPU",
                "GpuIntel": "GPU",
                "Storage": "Drive",
                "Memory": "RAM",
            }.get(hardware_type)
        if category not in {"CPU", "GPU", "Drive", "RAM"}:
            continue

        name = sensor.get("name")
        if (
            isinstance(name, str)
            and any(
                marker in name.lower()
                for marker in (
                    "limit",
                    "threshold",
                    "warning",
                    "critical",
                    "resolution",
                )
            )
        ):
            continue

        hardware = sensor.get("hardware")
        sensor_type = sensor.get("type")
        if (
            isinstance(hardware, str)
            and isinstance(name, str)
            and isinstance(sensor_type, str)
        ):
            sensor_key = (category, hardware, name, sensor_type)
            if sensor_key in seen_sensor_keys:
                continue
            seen_sensor_keys.add(sensor_key)

        sensor = {**sensor, "category": category}
        value = sensor.get("value")
        if (
            isinstance(value, (int, float))
            and (
                not math.isfinite(value)
                or value <= 0
                or value > MAX_TEMPERATURE_CELSIUS
            )
        ):
            sensor = {**sensor, "value": None}
        parsed_sensors.append(sensor)

    return parsed_sensors


def take_latest_complete_hardware_monitor_line(buffer):
    newline_index = buffer.rfind("\n")
    if newline_index < 0:
        return None, buffer

    complete_lines = buffer[:newline_index]
    remainder = buffer[newline_index + 1 :]
    return complete_lines.rsplit("\n", 1)[-1], remainder


def format_temperature(sensor):
    value = sensor.get("value")
    if (
        not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
        or value > MAX_TEMPERATURE_CELSIUS
    ):
        return "Unavailable"

    return f"{value:g} {sensor.get('unit', '°C')}"


def format_sensor_value(sensor):
    value = sensor.get("value")
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return "Unavailable"
    unit = sensor.get("unit", "")
    return f"{value:g} {unit}".strip()
