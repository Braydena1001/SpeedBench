import json
import subprocess

import psutil


def get_power_environment():
    battery = psutil.sensors_battery()
    battery_present = battery is not None
    battery_percent = round(battery.percent, 1) if battery else None
    power_plugged = bool(battery.power_plugged) if battery else None
    power_plan = "Unknown"

    script = (
        "$scheme = powercfg /getactivescheme 2>$null; "
        "if ($scheme) { $scheme }"
    )
    try:
        output = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", script],
            text=True,
            timeout=10,
        ).strip()
        power_plan = output or "Unknown"
    except (OSError, subprocess.SubprocessError):
        pass

    return {
        "battery_present": battery_present,
        "battery_percent": battery_percent,
        "power_plugged": power_plugged,
        "power_plan": power_plan,
    }
