
from pathlib import Path

from PyInstaller.utils.hooks import collect_all


# =================================================
# PROJECT PATHS
# =================================================

PROJECT_FOLDER = Path(SPECPATH).resolve().parent

MAIN_SCRIPT = PROJECT_FOLDER / "app" / "main.py"
APP_ICON = PROJECT_FOLDER / "assets" / "SpeedBench.ico"

ENGINE_EXECUTABLE = (
    PROJECT_FOLDER
    / "engine"
    / "build"
    / "Release"
    / "SpeedBenchEngine.exe"
)

HARDWARE_MONITOR_EXECUTABLE = (
    PROJECT_FOLDER
    / "hardware_monitor"
    / "bin"
    / "Release"
    / "net10.0"
    / "win-x64"
    / "publish"
    / "SpeedBenchHardwareMonitor.exe"
)


if not MAIN_SCRIPT.exists():
    raise FileNotFoundError(
        f"SpeedBench main.py not found: {MAIN_SCRIPT}"
    )

if not ENGINE_EXECUTABLE.exists():
    raise FileNotFoundError(
        f"C++ benchmark engine not found: {ENGINE_EXECUTABLE}"
    )

if not APP_ICON.exists():
    raise FileNotFoundError(
        f"SpeedBench icon not found: {APP_ICON}"
    )


# =================================================
# COLLECT MATPLOTLIB DEPENDENCIES
# =================================================

(
    matplotlib_datas,
    matplotlib_binaries,
    matplotlib_hiddenimports,
) = collect_all("matplotlib")


# =================================================
# COLLECT WINDOWS KEYRING DEPENDENCIES
# =================================================

(
    keyring_datas,
    keyring_binaries,
    keyring_hiddenimports,
) = collect_all("keyring")

(
    pyopencl_datas,
    pyopencl_binaries,
    pyopencl_hiddenimports,
) = collect_all("pyopencl")


# =================================================
# ANALYZE APPLICATION
# =================================================

a = Analysis(
    [str(MAIN_SCRIPT)],

    pathex=[
        str(PROJECT_FOLDER)
    ],

    binaries=[
        *matplotlib_binaries,
        *keyring_binaries,
        *pyopencl_binaries,
        (
            str(ENGINE_EXECUTABLE),
            "engine/build/Release"
        ),
        *(
            [
                (
                    str(HARDWARE_MONITOR_EXECUTABLE),
                    "hardware_monitor",
                )
            ]
            if HARDWARE_MONITOR_EXECUTABLE.exists()
            else []
        ),
    ],

    datas=[
        (str(APP_ICON), "assets"),
        *matplotlib_datas,
        *keyring_datas,
        *pyopencl_datas,
    ],

    hiddenimports=[
        *matplotlib_hiddenimports,
        *keyring_hiddenimports,
        *pyopencl_hiddenimports,

        "matplotlib.backends.backend_qtagg",

        # Qt Multimedia audio support
        "PySide6.QtMultimedia",

        # Windows Credential Manager
        "keyring.backends.Windows",
    ],

    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)


# =================================================
# CREATE PYTHON ARCHIVE
# =================================================

pyz = PYZ(a.pure)


# =================================================
# CREATE WINDOWS EXECUTABLE
# =================================================

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SpeedBench",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    uac_admin=True,
    icon=str(APP_ICON),
    console=False,
    disable_windowed_traceback=False,
)


# =================================================
# COLLECT FINAL APPLICATION FOLDER
# =================================================

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="SpeedBench",
)
