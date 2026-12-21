
import subprocess
import psutil
import platform
import json
import os
import logging
import re

from app.system.dxgi import get_dxgi_adapters


_LOGGER = logging.getLogger(__name__)


def get_system_info():
    windows_data = _get_windows_hardware_info()

    cpu_name = windows_data.get("cpu_name") or "Unknown Processor"
    physical_cores = windows_data.get("physical_cores") or psutil.cpu_count(logical=False)
    logical_threads = windows_data.get("logical_threads") or psutil.cpu_count(logical=True)
    total_ram_gb = round(psutil.virtual_memory().total / (1024 ** 3), 1)

    return {
        "cpu_name": cpu_name,
        "physical_cores": physical_cores,
        "logical_threads": logical_threads,
        "total_ram": total_ram_gb,
        "os_name": windows_data.get("os_name") or platform.platform(),
        "os_version": windows_data.get("os_version") or platform.version(),
        "os_build": windows_data.get("os_build") or "",
        "architecture": windows_data.get("architecture") or platform.machine(),
        "computer_name": windows_data.get("computer_name") or platform.node(),
        "manufacturer": windows_data.get("manufacturer") or "Unknown",
        "model": windows_data.get("model") or "Unknown",
        "motherboard": windows_data.get("motherboard") or {},
        "bios": windows_data.get("bios") or {},
        "gpus": windows_data.get("gpus") or [],
        "disks": windows_data.get("disks") or [],
        "network_adapters": windows_data.get("network_adapters") or [],
        "boot_time": windows_data.get("boot_time") or "",
    }


def _get_windows_hardware_info():
    if platform.system().lower() != "windows":
        return {}

    script = r"""
$ErrorActionPreference = 'SilentlyContinue'
$computer = Get-CimInstance Win32_ComputerSystem
$operatingSystem = Get-CimInstance Win32_OperatingSystem
$processor = Get-CimInstance Win32_Processor | Select-Object -First 1
$motherboard = Get-CimInstance Win32_BaseBoard | Select-Object -First 1
$bios = Get-CimInstance Win32_BIOS | Select-Object -First 1
$gpus = @(Get-CimInstance Win32_VideoController | Where-Object { $_.Name } | Select-Object Name, DriverVersion, PNPDeviceID)
$vramEntries = @()
$displayClass = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
foreach ($key in Get-ChildItem $displayClass -ErrorAction SilentlyContinue) {
    $properties = Get-ItemProperty -LiteralPath $key.PSPath -ErrorAction SilentlyContinue
    $name = $properties.'HardwareInformation.AdapterString'
    if (-not $name) { $name = $properties.'DriverDesc' }
    $memory = $properties.'HardwareInformation.MemorySize'
    if ($name -and $memory) {
        $memoryBytes = 0
        if ($memory -is [byte[]]) {
            for ($i = 0; $i -lt [Math]::Min($memory.Length, 8); $i++) {
                $memoryBytes += ([long]$memory[$i] -shl (8 * $i))
            }
        } else {
            try { $memoryBytes = [long]$memory } catch {}
        }
        if ($memoryBytes -gt 0) {
            $vramEntries += @{ name = [string]$name; vramBytes = $memoryBytes }
        }
    }
}
$disks = @(Get-CimInstance Win32_DiskDrive | Select-Object Model, MediaType, Size, InterfaceType)
$network = @(Get-CimInstance Win32_NetworkAdapter | Where-Object { $_.NetEnabled -eq $true -or $_.PhysicalAdapter -eq $true } | Select-Object -First 10 Name, AdapterType, MACAddress, Speed)

@{
    cpuName = $processor.Name
    physicalCores = $processor.NumberOfCores
    logicalThreads = $processor.NumberOfLogicalProcessors
    osName = $operatingSystem.Caption
    osVersion = $operatingSystem.Version
    osBuild = $operatingSystem.BuildNumber
    architecture = $operatingSystem.OSArchitecture
    computerName = $computer.Name
    manufacturer = $computer.Manufacturer
    model = $computer.Model
    motherboard = @{
        manufacturer = $motherboard.Manufacturer
        product = $motherboard.Product
        serialNumber = $motherboard.SerialNumber
    }
    bios = @{
        manufacturer = $bios.Manufacturer
        name = $bios.Name
        version = $bios.Version
        releaseDate = $bios.ReleaseDate
    }
    gpus = $gpus
    vramEntries = $vramEntries
    disks = $disks
    networkAdapters = $network
    bootTime = $operatingSystem.LastBootUpTime
} | ConvertTo-Json -Compress -Depth 5
"""

    try:
        output = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", script],
            text=True,
            timeout=15
        )
        if not output.strip():
            return {}

        data = json.loads(output)
        gpus = data.get("gpus") or []
        if isinstance(gpus, dict):
            gpus = [gpus]
        motherboard = data.get("motherboard") or {}
        if isinstance(motherboard, dict):
            motherboard = dict(motherboard)
            motherboard["serialNumber"] = _normalize_motherboard_serial(
                motherboard.get("serialNumber")
            )

        vram_entries = _get_gpu_vram_entries(
            data.get("vramEntries") or []
        )
        try:
            dxgi_entries = get_dxgi_adapters()
        except (AttributeError, OSError) as error:
            _LOGGER.warning("Could not query GPU memory through DXGI: %s", error)
            dxgi_entries = []

        for gpu in gpus:
            accurate_vram = _find_dxgi_vram_for_gpu(
                gpu.get("PNPDeviceID"),
                dxgi_entries,
            )
            if accurate_vram is None:
                accurate_vram = _find_vram_for_gpu(
                    str(gpu.get("Name") or ""),
                    dxgi_entries,
                )
            if accurate_vram is None:
                accurate_vram = _find_vram_for_gpu(
                    str(gpu.get("Name") or ""),
                    vram_entries,
                )
            if accurate_vram:
                gpu["VramBytes"] = accurate_vram

        return {
            "cpu_name": data.get("cpuName"),
            "physical_cores": data.get("physicalCores"),
            "logical_threads": data.get("logicalThreads"),
            "os_name": data.get("osName"),
            "os_version": data.get("osVersion"),
            "os_build": data.get("osBuild"),
            "architecture": data.get("architecture"),
            "computer_name": data.get("computerName"),
            "manufacturer": data.get("manufacturer"),
            "model": data.get("model"),
            "motherboard": motherboard,
            "bios": data.get("bios") or {},
            "gpus": gpus,
            "disks": data.get("disks") or [],
            "network_adapters": data.get("networkAdapters") or [],
            "boot_time": str(data.get("bootTime") or ""),
        }
    except Exception:
        return {}


def _normalize_motherboard_serial(value):
    serial_number = str(value or "").strip()
    placeholder = re.sub(r"[^a-z0-9]", "", serial_number.lower())

    if placeholder in {
        "",
        "unknown",
        "none",
        "notspecified",
        "defaultstring",
        "systemserialnumber",
        "tobefilledbyoem",
        "tobefilledbytheoem",
        "tobefilledinbyoem",
        "tobefilledinoem",
        "tobefilledintheoem",
    }:
        return "Not programmed"

    return serial_number


def _get_gpu_vram_entries(registry_entries):
    vram_entries = []

    nvidia_smi = _find_nvidia_smi()
    if nvidia_smi:
        try:
            output = subprocess.check_output(
                [
                    nvidia_smi,
                    "--query-gpu=name,memory.total",
                    "--format=csv,noheader,nounits"
                ],
                text=True,
                timeout=8,
                stderr=subprocess.DEVNULL
            )
            for line in output.splitlines():
                parts = [part.strip() for part in line.split(",", 1)]
                if len(parts) == 2:
                    try:
                        memory_mib = float(parts[1])
                        vram_entries.append({
                            "name": parts[0],
                            "vramBytes": int(memory_mib * 1024 * 1024)
                        })
                    except (TypeError, ValueError):
                        pass
        except Exception:
            pass

    for entry in registry_entries:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "")
        try:
            memory_bytes = int(entry.get("vramBytes") or 0)
        except (TypeError, ValueError):
            memory_bytes = 0
        if name and memory_bytes > 0:
            vram_entries.append({
                "name": name,
                "vramBytes": memory_bytes
            })

    return vram_entries


def _find_nvidia_smi():
    try:
        subprocess.check_output(
            ["nvidia-smi", "--version"],
            text=True,
            timeout=3,
            stderr=subprocess.DEVNULL
        )
        return "nvidia-smi"
    except Exception:
        pass

    program_files = os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles")
    if program_files:
        candidate = os.path.join(
            program_files,
            "NVIDIA Corporation",
            "NVSMI",
            "nvidia-smi.exe"
        )
        if os.path.isfile(candidate):
            return candidate

    return None


def _find_vram_for_gpu(gpu_name, vram_entries):
    gpu_key = _normalize_gpu_name(gpu_name)
    if not gpu_key:
        return None

    exact_matches = []
    for entry in vram_entries:
        entry_key = _normalize_gpu_name(entry.get("name", ""))
        if entry_key == gpu_key:
            exact_matches.append(entry)

    memory_sizes = {
        entry.get("vramBytes")
        for entry in exact_matches
        if entry.get("vramBytes")
    }
    if len(memory_sizes) == 1:
        return memory_sizes.pop()

    return None


def _find_dxgi_vram_for_gpu(pnp_device_id, dxgi_entries):
    match = re.search(
        r"VEN_([0-9A-F]{4}).*?DEV_([0-9A-F]{4})"
        r"(?:.*?SUBSYS_([0-9A-F]{8}))?",
        str(pnp_device_id or ""),
        re.IGNORECASE,
    )
    if not match:
        return None

    vendor_id, device_id, sub_sys_id = match.groups()
    candidates = [
        entry
        for entry in dxgi_entries
        if entry.get("vendorId") == int(vendor_id, 16)
        and entry.get("deviceId") == int(device_id, 16)
    ]
    if sub_sys_id:
        candidates = [
            entry
            for entry in candidates
            if entry.get("subSysId") == int(sub_sys_id, 16)
        ]

    memory_sizes = {
        entry.get("vramBytes")
        for entry in candidates
        if entry.get("vramBytes")
    }
    if len(memory_sizes) == 1:
        return memory_sizes.pop()

    return None


def _normalize_gpu_name(name):
    return "".join(
        character.lower()
        for character in str(name)
        if character.isalnum()
    )
