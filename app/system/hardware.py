
import subprocess
import psutil


def get_system_info():

    # Detect processor name using Windows
    try:
        cpu_name = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_Processor | "
                "Select-Object -First 1 -ExpandProperty Name)"
            ],
            text=True,
            timeout=5
        ).strip()

    except Exception:
        cpu_name = "Unknown Processor"

    # Detect CPU cores and threads
    physical_cores = psutil.cpu_count(logical=False)
    logical_threads = psutil.cpu_count(logical=True)

    # Detect installed RAM
    total_ram = psutil.virtual_memory().total

    total_ram_gb = round(
        total_ram / (1024 ** 3), 1
    )

    return {
        "cpu_name": cpu_name,
        "physical_cores": physical_cores,
        "logical_threads": logical_threads,
        "total_ram": total_ram_gb
    }
