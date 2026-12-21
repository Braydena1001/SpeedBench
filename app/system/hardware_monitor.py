import json
import os
from pathlib import Path

def get_hardware_monitor_executable():
    project_folder = Path(__file__).resolve().parents[2]
    candidates = [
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


def format_temperature(sensor):
    value = sensor.get("value")
    if not isinstance(value, (int, float)) or value <= 0:
        return "Unavailable"

    return f"{value:g} {sensor.get('unit', '°C')}"
