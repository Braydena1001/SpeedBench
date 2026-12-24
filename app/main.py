
import json
import sys
import re
import math
import platform
import tempfile
import statistics
import webbrowser
import requests
from pathlib import Path
from datetime import datetime

from app.ui.beta_access import BetaAccessSettings
from app.ui.sorting_visualizer import SortingVisualizer

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QFileDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QStackedWidget,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QComboBox,
    QScrollArea,
    QCheckBox,
    QProgressBar,
    QSpinBox,
    QTextEdit,
    QInputDialog,
    QLineEdit,
    QDoubleSpinBox,
)

from PySide6.QtCore import Qt, QSettings, QTimer, QThread, QProcess, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPixmap
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QSplashScreen

from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

from app.system.hardware import get_system_info
from app.system.hardware_monitor import (
    MAX_TEMPERATURE_CELSIUS,
    format_temperature,
    get_hardware_monitor_executable,
    take_latest_complete_hardware_monitor_line,
    parse_hardware_monitor_line,
    parse_hardware_monitor_sensors,
)
from app.system.processes import get_top_processes_by_memory
from app.core.benchmark import BenchmarkRunner
from app.core.benchmark_patterns import BENCHMARK_INPUT_PATTERNS
from app.core.database import SpeedBenchDatabase
from app.core.api_client import SpeedBenchAPI
from app.core.settings import get_bool_setting
from app.core.profiles import compare_benchmark_profiles
from app.core.scoring import (
    get_overall_category_scores,
    sorting_score_points,
)
from app.core.reports import write_html_benchmark_report
from app.core.environment import get_power_environment
from app.core.device_benchmarks import (
    get_gpu_devices,
    run_gpu_benchmark,
    run_gpu_memory_benchmark,
    run_gpu_precision_benchmark,
    run_gpu_shader_benchmark,
    run_cpu_workload_benchmark,
    run_memory_benchmark,
    run_network_benchmark,
    run_storage_benchmark,
)

def get_app_icon_path():
    application_folder = Path(
        getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])
    )
    icon_path = application_folder / "assets" / "SpeedBench.ico"
    if not icon_path.is_file():
        raise FileNotFoundError(f"SpeedBench icon not found: {icon_path}")
    return icon_path


class DeviceBenchmarkWorker(QThread):

    completed = Signal(str, object)
    failed = Signal(str, str)

    def __init__(self, benchmark_type, benchmark, parent=None):
        super().__init__(parent)
        self.benchmark_type = benchmark_type
        self.benchmark = benchmark

    def run(self):
        try:
            result = self.benchmark()
            if self.isInterruptionRequested():
                self.failed.emit(self.benchmark_type, "Cancelled")
                return
            self.completed.emit(self.benchmark_type, result)
        except Exception as error:
            self.failed.emit(self.benchmark_type, str(error))


class SystemInfoWorker(QThread):

    completed = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            self.completed.emit(get_system_info())
        except Exception as error:
            self.failed.emit(str(error))


class SpeedBench(QMainWindow):

    startup_ready = Signal()

    BENCHMARK_VERSION = "0.4.5"
    THEMES = {
        "Dark": {
            "window": "#111318", "sidebar": "#191C23", "panel": "#191C23",
            "input": "#242832", "border": "#292D36", "hover": "#343A48",
            "text": "#E8EAF0", "muted": "#9299A8", "accent": "#315BEA",
            "accent_hover": "#416CFB", "chart": "#191C23", "grid": "#343A48",
            "title": "#FFFFFF", "code": "#0C0E12",
        },
        "Light": {
            "window": "#F4F6FA", "sidebar": "#FFFFFF", "panel": "#FFFFFF",
            "input": "#FFFFFF", "border": "#DDE2EA", "hover": "#DDE3EE",
            "text": "#1E2430", "muted": "#697386", "accent": "#315BEA",
            "accent_hover": "#416CFB", "chart": "#FFFFFF", "grid": "#CCD3DF",
            "title": "#171A21", "code": "#FFFFFF",
        },
        "Midnight": {
            "window": "#090B18", "sidebar": "#11142A", "panel": "#15182E",
            "input": "#20243D", "border": "#292E50", "hover": "#30365C",
            "text": "#ECEEFF", "muted": "#A6ABD0", "accent": "#7C6CF2",
            "accent_hover": "#9586FF", "chart": "#15182E", "grid": "#30365C",
            "title": "#FFFFFF", "code": "#090B18",
        },
        "Ocean": {
            "window": "#07151A", "sidebar": "#0C2027", "panel": "#102831",
            "input": "#173842", "border": "#1D4652", "hover": "#235460",
            "text": "#E7F7F5", "muted": "#9BC3C3", "accent": "#18A999",
            "accent_hover": "#23C7B3", "chart": "#102831", "grid": "#235460",
            "title": "#F3FFFD", "code": "#07151A",
        },
        "Forest": {
            "window": "#0D1711", "sidebar": "#122018", "panel": "#172920",
            "input": "#20382A", "border": "#294A35", "hover": "#315740",
            "text": "#EDF7EF", "muted": "#A2BAA8", "accent": "#4BA36A",
            "accent_hover": "#61C382", "chart": "#172920", "grid": "#315740",
            "title": "#F5FFF7", "code": "#0D1711",
        },
        "Sunset": {
            "window": "#1A1118", "sidebar": "#24151F", "panel": "#2D1A27",
            "input": "#412737", "border": "#563548", "hover": "#654052",
            "text": "#FFF1F5", "muted": "#CFAABC", "accent": "#C45B73",
            "accent_hover": "#E1788E", "chart": "#2D1A27", "grid": "#654052",
            "title": "#FFF7F9", "code": "#1A1118",
        },
        "Dracula": {
            "window": "#1E1F29", "sidebar": "#282A36", "panel": "#282A36",
            "input": "#343746", "border": "#44475A", "hover": "#44475A",
            "text": "#F8F8F2", "muted": "#C6C8D1", "accent": "#BD93F9",
            "accent_hover": "#D6ACFF", "chart": "#282A36", "grid": "#44475A",
            "title": "#F8F8F2", "code": "#191A21",
        },
        "Nord": {
            "window": "#2E3440", "sidebar": "#3B4252", "panel": "#3B4252",
            "input": "#434C5E", "border": "#4C566A", "hover": "#4C566A",
            "text": "#ECEFF4", "muted": "#D8DEE9", "accent": "#88C0D0",
            "accent_hover": "#8FBCBB", "chart": "#3B4252", "grid": "#4C566A",
            "title": "#ECEFF4", "code": "#2E3440",
        },
        "Rose": {
            "window": "#21151D", "sidebar": "#2B1B26", "panel": "#32202C",
            "input": "#432A3A", "border": "#59384D", "hover": "#67415A",
            "text": "#FFF0F6", "muted": "#D3AFC1", "accent": "#E879A9",
            "accent_hover": "#F49BC1", "chart": "#32202C", "grid": "#67415A",
            "title": "#FFF7FA", "code": "#1A1017",
        },
        "Solarized": {
            "window": "#FDF6E3", "sidebar": "#EEE8D5", "panel": "#EEE8D5",
            "input": "#FDF6E3", "border": "#D6CEBA", "hover": "#E3DCC9",
            "text": "#073642", "muted": "#586E75", "accent": "#268BD2",
            "accent_hover": "#1B6FA8", "chart": "#EEE8D5", "grid": "#C9C1AD",
            "title": "#002B36", "code": "#FDF6E3",
        },
        "Terminal": {
            "window": "#000000", "sidebar": "#050805", "panel": "#080D08",
            "input": "#101810", "border": "#275C2B", "hover": "#18351B",
            "text": "#D8FFD8", "muted": "#80C980", "accent": "#008F11",
            "accent_hover": "#00B51A", "chart": "#080D08", "grid": "#275C2B",
            "title": "#8AFF8A", "code": "#000000",
        },
    }

    def __init__(self):
        super().__init__()

        app_icon = QIcon(str(get_app_icon_path()))
        if app_icon.isNull():
            raise RuntimeError("Could not load the SpeedBench application icon.")
        self.setWindowIcon(app_icon)

        self.system_info = {
            "cpu_name": "Detecting system...",
            "physical_cores": 1,
            "logical_threads": 1,
            "total_ram": 0,
            "os_name": "Unknown",
            "os_version": "Unknown",
            "os_build": "",
            "architecture": "Unknown",
            "computer_name": "Unknown",
            "manufacturer": "Unknown",
            "model": "Unknown",
            "motherboard": {},
            "bios": {},
            "gpus": [],
            "disks": [],
            "network_adapters": [],
            "boot_time": "",
        }
        self.system_info_ready = False
        self.system_info_worker = None
        self.close_after_system_info = False
        self.startup_complete = False
        self.startup_system_info_complete = False
        self.startup_temperatures_complete = False
        self.startup_gpu_discovery_complete = False
        self.gpu_discovery_worker = None
        self.close_after_gpu_discovery = False
        self.database = SpeedBenchDatabase()
        self.benchmark_runner = BenchmarkRunner(self)

        # Online API client
        self.api = SpeedBenchAPI()

        # Most recently completed benchmark
        self.last_benchmark_results = None
        self.last_submission_id = None
        self.last_benchmark_thread_count = None
        self.benchmark_cancel_requested = False
        self.current_thread_count = 1
        self.visualization_trace_path = None
        self.stress_duration_seconds = 60
        self.stress_stop_requested = False
        self.stress_output_buffer = ""
        self.force_quit_requested = False
        self.device_workers = []
        self.hardware_monitor_output = ""
        self.hardware_sensor_categories = ("CPU", "GPU", "Drive", "RAM")
        self.hardware_sensor_tables = {}
        self.hardware_sensor_empty_labels = {}
        self.hardware_sensor_keys = {
            category: [] for category in self.hardware_sensor_categories
        }
        self.hardware_monitor_restart_requested = False
        self.hardware_monitor_process = QProcess(self)
        self.hardware_monitor_process.started.connect(
            self.hardware_monitor_started
        )
        self.hardware_monitor_process.finished.connect(
            self.hardware_monitor_finished
        )
        self.hardware_monitor_process.errorOccurred.connect(
            self.hardware_monitor_error
        )
        self.hardware_monitor_process.readyReadStandardOutput.connect(
            self.read_hardware_monitor_output
        )
        self.hardware_monitor_process.readyReadStandardError.connect(
            self.read_hardware_monitor_error
        )
        self.hardware_monitor_stop_timer = QTimer(self)
        self.hardware_monitor_stop_timer.setSingleShot(True)
        self.hardware_monitor_stop_timer.setInterval(3000)
        self.hardware_monitor_stop_timer.timeout.connect(
            self.kill_hardware_monitor
        )
        self.hardware_monitor_startup_timer = QTimer(self)
        self.hardware_monitor_startup_timer.setSingleShot(True)
        self.hardware_monitor_startup_timer.setInterval(10000)
        self.hardware_monitor_startup_timer.timeout.connect(
            self.hardware_monitor_startup_timeout
        )
        self.gpu_discovery_startup_timer = QTimer(self)
        self.gpu_discovery_startup_timer.setSingleShot(True)
        self.gpu_discovery_startup_timer.setInterval(10000)
        self.gpu_discovery_startup_timer.timeout.connect(
            self.gpu_discovery_startup_timeout
        )

        # Remember which benchmark the visualization trace belongs to.
        self.pending_visualization_algorithm = None
        self.pending_visualization_dataset = None

        self.benchmark_runner.process.finished.connect(
            self.benchmark_finished
        )
        self.benchmark_runner.process.errorOccurred.connect(
            self.benchmark_process_error
        )
        self.benchmark_hang_timer = QTimer(self)
        self.benchmark_hang_timer.setSingleShot(True)
        self.benchmark_hang_timer.timeout.connect(
            self.benchmark_process_hang
        )
        self.stress_sensor_timer = QTimer(self)
        self.stress_sensor_timer.setInterval(2000)
        self.stress_sensor_timer.timeout.connect(
            self.refresh_stress_sensor_summary
        )

        self.benchmark_runner.output_received.connect(
            self.handle_live_output
        )

        self.benchmark_runner.visualization_finished.connect(
            self.handle_visualization_finished
        )
        self.benchmark_runner.visualization_process.errorOccurred.connect(
            self.visualization_process_error
        )

        self.benchmark_runner.stress_output_received.connect(
            self.handle_stress_output
        )

        self.benchmark_runner.stress_finished.connect(
            self.handle_stress_finished
        )
        self.benchmark_runner.stress_process.errorOccurred.connect(
            self.stress_process_error
        )

        self.dataset_sizes = [
            100000,
            1000000,
            10000000
        ]

        self.algorithms = [
            "Merge Sort",
            "Quick Sort",
            "Heap Sort",
            "std::sort",
            "Shell Sort",
            "Radix Sort",
            "TimSort",
        ]

        self.test_count = self.database.get_result_count()

        self.latest_merge_time = (
            self.database.get_latest_merge_result(
                self.system_info["cpu_name"]
            )
        )

        self.best_merge_time = (
            self.database.get_best_merge_result(
                self.system_info["cpu_name"]
            )
        )
        self.current_input_pattern = "random"
        self.last_benchmark_input_pattern = "random"

        self.current_datasets = []
        self.completed_stages = 0
        self.total_stages = 0
        self.current_dataset = None
        self.current_algorithm = None

        self.setWindowTitle("SpeedBench")
        self.resize(1250, 820)
        self.setMinimumSize(1000, 650)

        self.settings_store = QSettings("SpeedBench", "SpeedBench")
        stored_theme = self.settings_store.value("appearance/theme", "Dark")
        stored_theme = str(stored_theme)
        self.current_theme = (
            stored_theme if stored_theme in self.THEMES else "Dark"
        )
        self.current_palette = dict(self.THEMES[self.current_theme])

        self.dark_stylesheet = """
            QMainWindow {
                background-color: #111318;
            }

            QWidget {
                color: #E8EAF0;
                font-family: Segoe UI;
                font-size: 14px;
            }

            QFrame#Sidebar {
                background-color: #191C23;
                border-right: 1px solid #292D36;
            }

            QLabel#Logo {
                font-size: 25px;
                font-weight: bold;
                color: #FFFFFF;
                padding: 15px;
            }

            QLabel#PageTitle {
                font-size: 27px;
                font-weight: bold;
                color: #FFFFFF;
            }

            QLabel#BenchmarkSectionTitle {
                font-size: 17px;
                font-weight: bold;
                color: #FFFFFF;
            }

            QLabel#BenchmarkHelpTitle {
                font-size: 14px;
                font-weight: bold;
                color: #FFFFFF;
            }

            QLabel#Muted {
                color: #9299A8;
            }

            QPushButton {
                background-color: #242832;
                border: none;
                border-radius: 7px;
                padding: 12px;
                text-align: left;
            }

            QPushButton:hover {
                background-color: #343A48;
            }

            QPushButton#ActiveNav {
                background-color: #315BEA;
                color: white;
            }

            QPushButton#RunButton {
                background-color: #315BEA;
                color: white;
                font-size: 16px;
                font-weight: bold;
                padding: 16px;
                text-align: center;
            }

            QPushButton#RunButton:hover {
                background-color: #416CFB;
            }

            QPushButton#RunButton:disabled {
                background-color: #343A48;
                color: #9299A8;
            }

            QPushButton#UploadButton {
                background-color: #167B55;
                color: white;
                font-size: 15px;
                font-weight: bold;
                padding: 14px;
                text-align: center;
            }

            QPushButton#UploadButton:hover {
                background-color: #1B9869;
            }

            QPushButton#UploadButton:disabled {
                background-color: #343A48;
                color: #9299A8;
            }

            QPushButton#StopButton {
                background-color: #8B2F38;
                color: white;
                font-weight: bold;
                padding: 14px;
                text-align: center;
            }

            QPushButton#StopButton:hover {
                background-color: #A83A45;
            }

            QPushButton#StopButton:disabled {
                background-color: #343A48;
                color: #9299A8;
            }

            QFrame#Panel {
                background-color: #191C23;
                border: 1px solid #292D36;
                border-radius: 10px;
            }

            QFrame#BenchmarkGuideItem {
                background-color: #20242D;
                border: 1px solid #292D36;
                border-radius: 7px;
            }

            QTableWidget {
                background-color: #191C23;
                border: 1px solid #292D36;
                gridline-color: #292D36;
                selection-background-color: #315BEA;
                selection-color: white;
            }

            QHeaderView::section {
                background-color: #242832;
                color: #E8EAF0;
                padding: 8px;
                border: none;
            }

            QComboBox {
                background-color: #242832;
                border: 1px solid #343A48;
                border-radius: 6px;
                padding: 9px;
                min-width: 130px;
            }

            QComboBox QAbstractItemView {
                background-color: #242832;
                selection-background-color: #315BEA;
                color: white;
            }

            QScrollArea {
                border: none;
                background-color: #111318;
            }

            QTextEdit {
                background-color: #0C0E12;
                border: 1px solid #292D36;
                border-radius: 7px;
                color: #B8C9D8;
                font-family: Consolas;
                font-size: 12px;
                padding: 10px;
            }

            QProgressBar {
                background-color: #242832;
                border: none;
                border-radius: 5px;
                height: 15px;
                text-align: center;
            }

            QProgressBar::chunk {
                background-color: #315BEA;
                border-radius: 5px;
            }

            QCheckBox {
                spacing: 9px;
            }

            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
        """
        self.setStyleSheet(self.dark_stylesheet)

        # Main container
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 15, 12, 15)

        logo = QLabel("SpeedBench")
        logo.setObjectName("Logo")

        sidebar_layout.addWidget(logo)
        sidebar_layout.addSpacing(20)

        self.pages = QStackedWidget()

        navigation = [
            ("Dashboard", 0),
            ("System Specs", 1),
            ("Hardware Monitor", 2),
            ("Benchmark", 3),
            ("CPU Stress Test", 4),
            ("Leaderboards", 5),
            ("History", 6),
            ("Visualizer", 7),
            ("Process Memory", 8),
            ("Settings", 9),
            ("Profiles", 10),
        ]

        self.nav_buttons = []

        for name, index in navigation:

            button = QPushButton(name)

            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            button.clicked.connect(
                lambda checked=False, i=index:
                self.change_page(i)
            )

            sidebar_layout.addWidget(button)
            self.nav_buttons.append(button)

        sidebar_layout.addStretch()

        version = QLabel(f"SpeedBench v{self.BENCHMARK_VERSION}")
        version.setObjectName("Muted")

        version.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        sidebar_layout.addWidget(version)

        self.check_updates_button = QPushButton("Check for Updates")
        self.check_updates_button.clicked.connect(
            self.check_for_application_updates
        )
        sidebar_layout.addWidget(self.check_updates_button)

        # Pages
        self.pages.addWidget(self.create_dashboard())
        self.pages.addWidget(self.create_system_specs_page())
        self.pages.addWidget(self.create_hardware_monitor_page())
        self.pages.addWidget(self.create_benchmark_page())
        self.pages.addWidget(self.create_stress_test_page())
        self.pages.addWidget(self.create_leaderboards_page())
        self.pages.addWidget(self.create_history_page())

        self.sorting_visualizer = SortingVisualizer()
        self.pages.addWidget(self.sorting_visualizer)
        self.pages.addWidget(self.create_process_memory_page())

        self.settings_page = BetaAccessSettings(
            self.api,
            theme=self.current_theme,
            theme_callback=self.apply_theme
        )
        self.pages.addWidget(self.settings_page)
        self.pages.addWidget(self.create_profiles_page())

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.pages)

        self.change_page(0)

        self.apply_theme(self.current_theme)
        self.setup_tray()

    def start_initialization(self):
        self.hardware_monitor_startup_timer.start()
        self.gpu_discovery_startup_timer.start()
        self.start_system_info_refresh()
        self.start_hardware_monitor()
        self.discover_gpus()

    def check_startup_ready(self):
        if (
            self.startup_complete
            or not self.startup_system_info_complete
            or not self.startup_temperatures_complete
            or not self.startup_gpu_discovery_complete
        ):
            return

        self.startup_complete = True
        self.hardware_monitor_startup_timer.stop()
        self.gpu_discovery_startup_timer.stop()
        self.startup_ready.emit()

    # =================================================
    # DASHBOARD
    # =================================================

    def create_dashboard(self):

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        page = QWidget()
        layout = QVBoxLayout(page)

        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("Dashboard")
        title.setObjectName("PageTitle")

        subtitle = QLabel(
            "Monitor your system and run CPU sorting benchmarks."
        )
        subtitle.setObjectName("Muted")

        layout.addWidget(title)
        layout.addWidget(subtitle)

        cpu_panel = QFrame()
        cpu_panel.setObjectName("Panel")

        cpu_layout = QVBoxLayout(cpu_panel)
        cpu_layout.setContentsMargins(22, 20, 22, 20)

        cpu_heading = QLabel("PROCESSOR")
        cpu_heading.setObjectName("Muted")

        self.dashboard_cpu_name = QLabel(self.system_info["cpu_name"])
        self.dashboard_cpu_name.setStyleSheet(
            "font-size: 21px; font-weight: bold;"
        )

        self.dashboard_cpu_specs = QLabel(
            f'{self.system_info["physical_cores"]} Physical Cores  |  '
            f'{self.system_info["logical_threads"]} Logical Threads  |  '
            f'{self.system_info["total_ram"]} GB RAM'
        )
        self.dashboard_cpu_specs.setObjectName("Muted")

        cpu_layout.addWidget(cpu_heading)
        cpu_layout.addWidget(self.dashboard_cpu_name)
        cpu_layout.addWidget(self.dashboard_cpu_specs)

        layout.addWidget(cpu_panel)

        environment = get_power_environment()
        battery_text = (
            f"{environment['battery_percent']:.1f}%"
            if environment["battery_present"] and environment["battery_percent"] is not None
            else "Not detected"
        )
        ac_text = (
            "AC connected"
            if environment["power_plugged"] is True
            else "Battery mode"
            if environment["power_plugged"] is False
            else "Unknown"
        )
        environment_label = QLabel(
            f"POWER CONTEXT — {ac_text} | Battery: {battery_text} | "
            f'Power plan: {environment["power_plan"]}'
        )
        environment_label.setObjectName("Muted")
        environment_label.setWordWrap(True)
        layout.addWidget(environment_label)

        # Statistics
        stats_layout = QHBoxLayout()

        latest_panel = QFrame()
        latest_panel.setObjectName("Panel")
        latest_layout = QVBoxLayout(latest_panel)
        latest_layout.setContentsMargins(18, 18, 18, 18)

        latest_heading = QLabel(
            "Latest 1M Merge Sort (random input, all modes)"
        )
        latest_heading.setObjectName("Muted")

        self.latest_merge_label = QLabel(
            self.format_time(self.latest_merge_time)
        )
        self.latest_merge_label.setStyleSheet(
            "font-size: 19px; font-weight: bold;"
        )

        latest_layout.addWidget(latest_heading)
        latest_layout.addWidget(self.latest_merge_label)

        best_panel = QFrame()
        best_panel.setObjectName("Panel")
        best_layout = QVBoxLayout(best_panel)
        best_layout.setContentsMargins(18, 18, 18, 18)

        best_heading = QLabel(
            "Best 1M Merge Sort (random input, all modes)"
        )
        best_heading.setObjectName("Muted")

        self.best_merge_label = QLabel(
            self.format_time(self.best_merge_time)
        )
        self.best_merge_label.setStyleSheet(
            "font-size: 19px; font-weight: bold;"
        )

        best_layout.addWidget(best_heading)
        best_layout.addWidget(self.best_merge_label)

        tests_panel = QFrame()
        tests_panel.setObjectName("Panel")
        tests_layout = QVBoxLayout(tests_panel)
        tests_layout.setContentsMargins(18, 18, 18, 18)

        tests_heading = QLabel("Benchmark Sessions")
        tests_heading.setObjectName("Muted")

        self.tests_completed_label = QLabel(str(self.test_count))
        self.tests_completed_label.setStyleSheet(
            "font-size: 19px; font-weight: bold;"
        )

        tests_layout.addWidget(tests_heading)
        tests_layout.addWidget(self.tests_completed_label)

        stats_layout.addWidget(latest_panel)
        stats_layout.addWidget(best_panel)
        stats_layout.addWidget(tests_panel)

        layout.addLayout(stats_layout)

        scores_panel = QFrame()
        scores_panel.setObjectName("Panel")
        scores_layout = QVBoxLayout(scores_panel)
        scores_layout.setContentsMargins(22, 20, 22, 20)
        scores_layout.setSpacing(10)
        scores_heading = QLabel("BENCHMARK CATEGORY SCORES (POINTS)")
        scores_heading.setObjectName("Muted")
        scores_layout.addWidget(scores_heading)
        self.dashboard_category_scores_layout = QHBoxLayout()
        scores_layout.addLayout(self.dashboard_category_scores_layout)
        layout.addWidget(scores_panel)
        self.refresh_overall_category_scores()

        # Latest results
        results_panel = QFrame()
        results_panel.setObjectName("Panel")

        results_layout = QVBoxLayout(results_panel)
        results_layout.setContentsMargins(22, 20, 22, 20)

        self.dashboard_results_heading = QLabel(
            "LATEST BENCHMARK RESULTS — 1 MILLION NUMBERS"
        )
        self.dashboard_results_heading.setObjectName("Muted")

        results_layout.addWidget(self.dashboard_results_heading)

        self.algorithm_labels = {}

        for algorithm in self.algorithms:

            label = QLabel(f"{algorithm}: Not run yet")
            label.setStyleSheet(
                "font-size: 16px; font-weight: bold;"
            )

            self.algorithm_labels[algorithm] = label
            results_layout.addWidget(label)

        layout.addWidget(results_panel)

        # Performance chart
        chart_panel = QFrame()
        chart_panel.setObjectName("Panel")

        chart_layout = QVBoxLayout(chart_panel)
        chart_layout.setContentsMargins(22, 20, 22, 20)
        chart_layout.setSpacing(15)

        chart_heading = QLabel("PERFORMANCE HISTORY")
        chart_heading.setObjectName("Muted")
        chart_layout.addWidget(chart_heading)

        chart_filters = QHBoxLayout()

        self.chart_algorithm_filter = QComboBox()
        self.chart_algorithm_filter.addItems(self.algorithms)

        self.chart_dataset_filter = QComboBox()
        self.chart_dataset_filter.addItem("100K", 100000)
        self.chart_dataset_filter.addItem("1M", 1000000)
        self.chart_dataset_filter.addItem("10M", 10000000)
        self.chart_dataset_filter.setCurrentIndex(1)

        self.chart_thread_filter = QComboBox()
        logical_threads = max(
            1,
            min(512, int(self.system_info.get("logical_threads") or 1))
        )

        for thread_count in range(1, logical_threads + 1):
            self.chart_thread_filter.addItem(
                self.get_execution_mode(thread_count),
                self.get_execution_mode(thread_count)
            )

        self.chart_thread_filter.addItem("All modes", "All modes")

        self.chart_pattern_filter = QComboBox()
        for pattern, label in BENCHMARK_INPUT_PATTERNS:
            self.chart_pattern_filter.addItem(label, pattern)

        chart_filters.addWidget(QLabel("Algorithm:"))
        chart_filters.addWidget(self.chart_algorithm_filter)
        chart_filters.addSpacing(15)
        chart_filters.addWidget(QLabel("Dataset:"))
        chart_filters.addWidget(self.chart_dataset_filter)
        chart_filters.addSpacing(15)
        chart_filters.addWidget(QLabel("Threads:"))
        chart_filters.addWidget(self.chart_thread_filter)
        chart_filters.addWidget(QLabel("Input:"))
        chart_filters.addWidget(self.chart_pattern_filter)
        chart_filters.addStretch()

        chart_layout.addLayout(chart_filters)

        self.performance_figure = Figure(
            figsize=(9, 3),
            dpi=100,
            facecolor="#191C23"
        )

        self.performance_canvas = FigureCanvasQTAgg(
            self.performance_figure
        )
        self.performance_canvas.setMinimumHeight(280)

        chart_layout.addWidget(self.performance_canvas)

        self.chart_status = QLabel("")
        self.chart_status.setObjectName("Muted")
        chart_layout.addWidget(self.chart_status)

        layout.addWidget(chart_panel)

        self.chart_algorithm_filter.currentIndexChanged.connect(
            self.refresh_performance_chart
        )

        self.chart_dataset_filter.currentIndexChanged.connect(
            self.refresh_performance_chart
        )

        self.chart_thread_filter.currentIndexChanged.connect(
            self.refresh_performance_chart
        )

        self.chart_pattern_filter.currentIndexChanged.connect(
            self.refresh_performance_chart
        )

        self.refresh_performance_chart()

        # Dashboard benchmark button
        self.run_button = QPushButton("Run CPU Benchmark")
        self.run_button.setObjectName("RunButton")

        self.run_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.run_button.clicked.connect(
            self.run_all_benchmarks
        )

        layout.addWidget(self.run_button)
        layout.addSpacing(10)

        scroll_area.setWidget(page)

        return scroll_area

    def refresh_overall_category_scores(self):
        if not hasattr(self, "dashboard_category_scores_layout"):
            return
        while self.dashboard_category_scores_layout.count():
            item = self.dashboard_category_scores_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        scores = get_overall_category_scores(
            self.database.get_all_history(),
            self.database.get_device_benchmarks(),
            self.last_benchmark_results,
        )
        for category, score in scores.items():
            panel = QFrame()
            panel.setObjectName("Panel")
            panel_layout = QVBoxLayout(panel)
            panel_layout.setContentsMargins(12, 10, 12, 10)
            heading = QLabel(category)
            heading.setObjectName("Muted")
            value = QLabel("Not run" if score is None else f"{score:,.0f} pts")
            value.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value.setStyleSheet("font-size: 18px; font-weight: bold;")
            panel_layout.addWidget(heading)
            panel_layout.addWidget(value)
            self.dashboard_category_scores_layout.addWidget(panel)

    # =================================================
    # SYSTEM SPECS
    # =================================================

    def create_system_specs_page(self):

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        page = QWidget()
        layout = QVBoxLayout(page)

        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("System Specs")
        title.setObjectName("PageTitle")

        subtitle = QLabel(
            "Complete hardware and operating system overview."
        )
        subtitle.setObjectName("Muted")

        layout.addWidget(title)
        layout.addWidget(subtitle)

        controls = QHBoxLayout()
        self.system_info_refresh_button = QPushButton(
            "Refresh System Information"
        )
        self.system_info_refresh_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.system_info_refresh_button.setFixedWidth(230)
        self.system_info_refresh_button.clicked.connect(
            self.start_system_info_refresh
        )
        controls.addWidget(self.system_info_refresh_button)
        self.system_specs_status = QLabel("Detecting system information...")
        self.system_specs_status.setObjectName("Muted")
        controls.addWidget(self.system_specs_status)
        controls.addStretch()
        layout.addLayout(controls)

        panel = QFrame()
        panel.setObjectName("Panel")

        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(12, 12, 12, 12)

        self.system_specs_table = QTableWidget()
        self.system_specs_table.setColumnCount(3)
        self.system_specs_table.setHorizontalHeaderLabels([
            "Category",
            "Component",
            "Details"
        ])
        self.system_specs_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.system_specs_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.system_specs_table.setAlternatingRowColors(True)
        self.system_specs_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.system_specs_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.system_specs_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )

        panel_layout.addWidget(self.system_specs_table)
        layout.addWidget(panel)

        self.refresh_system_specs()

        scroll_area.setWidget(page)
        return scroll_area

    def refresh_system_specs(self):

        if not hasattr(self, "system_specs_table"):
            return

        rows = [
            ("Operating System", "Name", self.system_info.get("os_name", "Unknown")),
            ("Operating System", "Version", self.system_info.get("os_version", "Unknown")),
            ("Operating System", "Build", self.system_info.get("os_build", "Unknown")),
            ("Operating System", "Architecture", self.system_info.get("architecture", "Unknown")),
            ("System", "Computer Name", self.system_info.get("computer_name", "Unknown")),
            ("System", "Manufacturer", self.system_info.get("manufacturer", "Unknown")),
            ("System", "Model", self.system_info.get("model", "Unknown")),
            ("Processor", "Name", self.system_info.get("cpu_name", "Unknown")),
            ("Processor", "Physical Cores",
             str(self.system_info.get("physical_cores") or "Unknown")),
            ("Processor", "Logical Threads",
             str(self.system_info.get("logical_threads") or "Unknown")),
            ("Memory", "Installed RAM",
             f'{self.system_info.get("total_ram", 0)} GB'),
        ]

        motherboard = self.system_info.get("motherboard") or {}
        rows.extend([
            ("Motherboard", "Manufacturer",
             motherboard.get("manufacturer", "Unknown")),
            ("Motherboard", "Model",
             motherboard.get("product", "Unknown")),
            ("Motherboard", "Serial Number",
             motherboard.get("serialNumber", "Unknown")),
        ])

        bios = self.system_info.get("bios") or {}
        rows.extend([
            ("BIOS", "Manufacturer", bios.get("manufacturer", "Unknown")),
            ("BIOS", "Name", bios.get("name", "Unknown")),
            ("BIOS", "Version", bios.get("version", "Unknown")),
            ("BIOS", "Release Date", bios.get("releaseDate", "Unknown")),
        ])

        gpus = self.system_info.get("gpus") or []
        if isinstance(gpus, dict):
            gpus = [gpus]
        for index, gpu in enumerate(gpus, start=1):
            adapter_ram = gpu.get("VramBytes")
            ram_detail = self.format_bytes(adapter_ram) if adapter_ram else "Unknown"
            rows.append((
                "Graphics",
                f"GPU {index}: {gpu.get('Name', 'Unknown')}",
                f"VRAM: {ram_detail} | Driver: {gpu.get('DriverVersion', 'Unknown')}"
            ))
        if not gpus:
            rows.append(("Graphics", "GPU", "Not detected"))

        disks = self.system_info.get("disks") or []
        if isinstance(disks, dict):
            disks = [disks]
        for index, disk in enumerate(disks, start=1):
            rows.append((
                "Storage",
                f"Disk {index}: {disk.get('Model', 'Unknown')}",
                f"{disk.get('MediaType', 'Unknown')} | "
                f"{disk.get('InterfaceType', 'Unknown')} | "
                f"{self.format_bytes(disk.get('Size'))}"
            ))
        if not disks:
            rows.append(("Storage", "Disk", "Not detected"))

        network_adapters = self.system_info.get("network_adapters") or []
        if isinstance(network_adapters, dict):
            network_adapters = [network_adapters]
        for index, adapter in enumerate(network_adapters, start=1):
            speed = adapter.get("Speed")
            speed_detail = self.format_network_speed(speed) if speed else "Unknown speed"
            rows.append((
                "Network",
                f"Adapter {index}: {adapter.get('Name', 'Unknown')}",
                f"{adapter.get('AdapterType', 'Unknown')} | "
                f"{adapter.get('MACAddress', 'Unknown MAC')} | {speed_detail}"
            ))
        if not network_adapters:
            rows.append(("Network", "Adapter", "Not detected"))

        if self.system_info.get("boot_time"):
            rows.append((
                "System",
                "Last Boot",
                str(self.system_info["boot_time"])
            ))

        self.system_specs_table.setRowCount(len(rows))
        for row, (category, component, details) in enumerate(rows):
            values = [category, component, str(details)]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                self.system_specs_table.setItem(row, column, item)

        self.system_specs_table.resizeRowsToContents()

    def start_system_info_refresh(self):
        if (
            self.system_info_worker is not None
            and self.system_info_worker.isRunning()
        ):
            return

        self.system_specs_status.setText("Detecting system information...")
        self.system_info_refresh_button.setEnabled(False)
        worker = SystemInfoWorker(self)
        worker.completed.connect(self.system_info_loaded)
        worker.failed.connect(self.system_info_failed)
        worker.finished.connect(self.system_info_worker_finished)
        worker.finished.connect(worker.deleteLater)
        self.system_info_worker = worker
        worker.start()

    def system_info_loaded(self, system_info):
        self.system_info = system_info
        self.system_info_ready = True
        self.dashboard_cpu_name.setText(system_info["cpu_name"])
        self.dashboard_cpu_specs.setText(
            f'{system_info["physical_cores"]} Physical Cores  |  '
            f'{system_info["logical_threads"]} Logical Threads  |  '
            f'{system_info["total_ram"]} GB RAM'
        )

        self.latest_merge_time = self.database.get_latest_merge_result(
            system_info["cpu_name"]
        )
        self.best_merge_time = self.database.get_best_merge_result(
            system_info["cpu_name"]
        )
        self.latest_merge_label.setText(
            self.format_time(self.latest_merge_time)
        )
        self.best_merge_label.setText(
            self.format_time(self.best_merge_time)
        )

        logical_threads = max(
            1,
            min(512, int(system_info.get("logical_threads") or 1)),
        )
        thread_options = [
            (self.get_thread_option_label(count), count)
            for count in range(1, logical_threads + 1)
        ]
        self.populate_thread_selector_options(
            self.thread_count_selector,
            thread_options,
        )
        self.populate_thread_selector_options(
            self.stress_thread_selector,
            thread_options,
        )
        chart_options = [
            (self.get_execution_mode(count), self.get_execution_mode(count))
            for count in range(1, logical_threads + 1)
        ]
        chart_options.append(("All modes", "All modes"))
        self.populate_thread_selector_options(
            self.chart_thread_filter,
            chart_options,
        )

        self.refresh_system_specs()
        self.refresh_performance_chart()
        self.system_specs_status.setText("System information updated.")
        self.startup_system_info_complete = True
        self.check_startup_ready()

    def system_info_failed(self, message):
        self.system_specs_status.setText(
            f"Could not detect system information: {message}"
        )
        self.startup_system_info_complete = True
        self.check_startup_ready()

    def system_info_worker_finished(self):
        self.system_info_worker = None
        self.system_info_refresh_button.setEnabled(True)
        if self.close_after_system_info:
            self.close_after_system_info = False
            QTimer.singleShot(0, self.close)

    @staticmethod
    def populate_thread_selector_options(selector, options):
        selected_value = selector.currentData()
        signals_were_blocked = selector.blockSignals(True)
        selector.clear()
        for label, value in options:
            selector.addItem(label, value)

        selected_index = selector.findData(selected_value)
        selector.setCurrentIndex(max(0, selected_index))
        selector.blockSignals(signals_were_blocked)

    def create_hardware_monitor_page(self):

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("Hardware Monitor")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "Live CPU, GPU, drive, and RAM temperatures."
        )
        subtitle.setObjectName("Muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        controls = QHBoxLayout()
        self.hardware_monitor_status = QLabel(
            "Open this page to start live monitoring."
        )
        self.hardware_monitor_status.setObjectName("Muted")
        controls.addWidget(self.hardware_monitor_status)
        controls.addStretch()

        refresh_button = QPushButton("Refresh")
        refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_button.clicked.connect(self.refresh_hardware_monitor)
        controls.addWidget(refresh_button)
        controls.addWidget(QLabel("Temperature alert:"))
        self.hardware_temperature_threshold = QDoubleSpinBox()
        self.hardware_temperature_threshold.setRange(30, 150)
        self.hardware_temperature_threshold.setValue(85)
        self.hardware_temperature_threshold.setSuffix(" °C")
        controls.addWidget(self.hardware_temperature_threshold)
        layout.addLayout(controls)

        sections_layout = QGridLayout()
        sections_layout.setHorizontalSpacing(16)
        sections_layout.setVerticalSpacing(16)
        for index, category in enumerate(self.hardware_sensor_categories):
            section = QFrame()
            section.setObjectName("Panel")
            section_layout = QVBoxLayout(section)
            section_layout.setContentsMargins(12, 12, 12, 12)

            heading = QLabel(category)
            heading_font = heading.font()
            heading_font.setBold(True)
            heading.setFont(heading_font)
            section_layout.addWidget(heading)

            table = QTableWidget()
            table.setColumnCount(3)
            table.setHorizontalHeaderLabels([
                "Hardware",
                "Sensor",
                "Temp",
            ])
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setSelectionBehavior(
                QTableWidget.SelectionBehavior.SelectRows
            )
            table.setAlternatingRowColors(True)
            table.verticalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.Fixed
            )
            table.verticalHeader().setDefaultSectionSize(24)
            table.horizontalHeader().setSectionResizeMode(
                0, QHeaderView.ResizeMode.Stretch
            )
            table.horizontalHeader().setSectionResizeMode(
                1, QHeaderView.ResizeMode.Stretch
            )
            table.horizontalHeader().setSectionResizeMode(
                2, QHeaderView.ResizeMode.ResizeToContents
            )
            table.setMinimumHeight(76)
            table.setMaximumHeight(156)
            table.setVisible(False)
            section_layout.addWidget(table)

            empty_label = QLabel("Waiting for readings...")
            empty_label.setObjectName("Muted")
            section_layout.addWidget(empty_label)
            self.hardware_sensor_tables[category] = table
            self.hardware_sensor_empty_labels[category] = empty_label
            sections_layout.addWidget(section, index // 2, index % 2)

        layout.addLayout(sections_layout)

        note = QLabel(
            "Sensor readings depend on LibreHardwareMonitor support and "
            "Windows sensor access. Temperature alerts are advisory; "
            "sensor availability "
            "and accuracy vary by hardware. Readings outside 0-150 °C are "
            "shown as unavailable."
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()

        scroll_area.setWidget(page)
        return scroll_area

    def refresh_hardware_monitor(self):
        self.hardware_monitor_restart_requested = True
        self.stop_hardware_monitor()
        if (
            self.hardware_monitor_process.state()
            == QProcess.ProcessState.NotRunning
        ):
            self.hardware_monitor_restart_requested = False
            self.start_hardware_monitor()

    def start_hardware_monitor(self):
        if (
            self.hardware_monitor_process.state()
            != QProcess.ProcessState.NotRunning
        ):
            return

        executable = get_hardware_monitor_executable()
        if executable is None:
            self.hardware_monitor_status.setText(
                "Temperature sensor helper is unavailable."
            )
            for category, table in self.hardware_sensor_tables.items():
                table.setRowCount(0)
                table.setVisible(False)
                self.hardware_sensor_empty_labels[category].setText(
                    "Sensor helper is unavailable."
                )
                self.hardware_sensor_empty_labels[category].setVisible(True)
                self.hardware_sensor_keys[category] = []
            self.startup_temperatures_complete = True
            self.check_startup_ready()
            return

        self.hardware_monitor_output = ""
        self.hardware_monitor_process.setProgram(str(executable))
        self.hardware_monitor_process.setArguments([])
        self.hardware_monitor_process.start()
        self.hardware_monitor_status.setText(
            "Starting hardware sensor helper..."
        )

    def stop_hardware_monitor(self):
        if (
            self.hardware_monitor_process.state()
            != QProcess.ProcessState.NotRunning
        ):
            self.hardware_monitor_process.terminate()
            self.hardware_monitor_stop_timer.start()

    def kill_hardware_monitor(self):
        if (
            self.hardware_monitor_process.state()
            != QProcess.ProcessState.NotRunning
        ):
            self.hardware_monitor_process.kill()

    def hardware_monitor_started(self):
        self.hardware_monitor_status.setText(
            "Live hardware sensor helper running."
        )

    def hardware_monitor_finished(self, exit_code, exit_status):
        self.hardware_monitor_stop_timer.stop()
        if not self.startup_temperatures_complete:
            self.startup_temperatures_complete = True
            self.check_startup_ready()

        if self.hardware_monitor_restart_requested:
            self.hardware_monitor_restart_requested = False
            if self.pages.currentIndex() == 2:
                self.start_hardware_monitor()
                return

        if self.pages.currentIndex() == 2:
            self.hardware_monitor_status.setText(
                "Hardware sensor helper stopped."
            )

    def hardware_monitor_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.hardware_monitor_stop_timer.stop()
            self.hardware_monitor_status.setText(
                "Could not start the temperature sensor helper: "
                f"{self.hardware_monitor_process.errorString()}"
            )
            self.startup_temperatures_complete = True
            self.check_startup_ready()

    def hardware_monitor_startup_timeout(self):
        if self.startup_temperatures_complete:
            return

        self.hardware_monitor_status.setText(
            "Sensor readings are delayed; monitoring will continue."
        )
        self.startup_temperatures_complete = True
        self.check_startup_ready()

    def read_hardware_monitor_output(self):
        data = bytes(
            self.hardware_monitor_process.readAllStandardOutput()
        )
        text = data.decode(errors="replace")
        self.hardware_monitor_output += text

        line, self.hardware_monitor_output = (
            take_latest_complete_hardware_monitor_line(
                self.hardware_monitor_output
            )
        )
        if line is None:
            return

        sensors = parse_hardware_monitor_sensors(line)
        if sensors is not None:
            self.update_hardware_sensor_table(sensors)
            self.startup_temperatures_complete = True
            self.hardware_monitor_startup_timer.stop()
            self.check_startup_ready()

    def read_hardware_monitor_error(self):
        data = bytes(
            self.hardware_monitor_process.readAllStandardError()
        )
        text = data.decode(errors="replace").strip()
        if text:
            self.hardware_monitor_status.setText(
                f"Sensor helper: {text}"
            )

    def update_hardware_sensor_table(self, sensors):
        grouped_sensors = {
            category: [] for category in self.hardware_sensor_categories
        }
        alert_sensors = []
        for sensor in sensors:
            category = sensor.get("category")
            if category not in grouped_sensors:
                continue

            hardware = sensor.get("hardware", "Unknown")
            name = sensor.get("name", "Unknown")
            sensor_key = (
                f'{category}:{hardware}:{name}'
            )
            value = sensor.get("value")
            valid_temperature = (
                isinstance(value, (int, float))
                and math.isfinite(value)
                and 0 < value <= MAX_TEMPERATURE_CELSIUS
            )
            if valid_temperature:
                if value >= self.hardware_temperature_threshold.value():
                    alert_sensors.append(
                        f'{sensor_key} ({value:g} '
                        f'{sensor.get("unit", "°C")})'
                    )

            values = [
                str(hardware),
                str(name),
                format_temperature(sensor),
            ]
            grouped_sensors[category].append((sensor_key, values))

        for category, rows in grouped_sensors.items():
            table = self.hardware_sensor_tables[category]
            sensor_keys = [sensor_key for sensor_key, _ in rows]
            rebuild_rows = sensor_keys != self.hardware_sensor_keys[category]
            table.setUpdatesEnabled(False)
            try:
                if rebuild_rows:
                    table.setRowCount(len(rows))
                    for row, (_, values) in enumerate(rows):
                        for column, value_text in enumerate(values):
                            item = QTableWidgetItem(value_text)
                            if column == 2:
                                item.setTextAlignment(
                                    Qt.AlignmentFlag.AlignRight
                                    | Qt.AlignmentFlag.AlignVCenter
                                )
                            table.setItem(row, column, item)
                    self.hardware_sensor_keys[category] = sensor_keys
                else:
                    for row, (_, values) in enumerate(rows):
                        item = table.item(row, 2)
                        if item is not None and item.text() != values[2]:
                            item.setText(values[2])
            finally:
                table.setUpdatesEnabled(True)

            has_sensors = bool(rows)
            table.setVisible(has_sensors)
            empty_label = self.hardware_sensor_empty_labels[category]
            empty_label.setVisible(not has_sensors)
            if not has_sensors:
                empty_label.setText("No readings available.")

        if alert_sensors:
            self.hardware_monitor_status.setText(
                "Temperature alert: " + ", ".join(alert_sensors)
            )
            self.hardware_monitor_status.setStyleSheet("color: #F04438;")
        else:
            self.hardware_monitor_status.setText(
                "Live hardware sensor helper running."
            )
            self.hardware_monitor_status.setStyleSheet("")

    def create_process_memory_page(self):

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("Process Memory")
        title.setObjectName("PageTitle")

        subtitle = QLabel(
            "See which running processes are using the most physical RAM."
        )
        subtitle.setObjectName("Muted")

        layout.addWidget(title)
        layout.addWidget(subtitle)

        controls = QHBoxLayout()
        self.process_memory_status = QLabel("Open this page to scan processes.")
        self.process_memory_status.setObjectName("Muted")
        controls.addWidget(self.process_memory_status)
        controls.addStretch()

        refresh_button = QPushButton("Refresh")
        refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_button.clicked.connect(self.refresh_process_memory)
        controls.addWidget(refresh_button)
        layout.addLayout(controls)

        panel = QFrame()
        panel.setObjectName("Panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(12, 12, 12, 12)

        self.process_memory_table = QTableWidget()
        self.process_memory_table.setColumnCount(6)
        self.process_memory_table.setHorizontalHeaderLabels([
            "Process",
            "PID",
            "RAM (MiB)",
            "RAM (%)",
            "Likely purpose and common memory factors",
            "Close advice",
        ])
        self.process_memory_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.process_memory_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.process_memory_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.process_memory_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.process_memory_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.process_memory_table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self.process_memory_table.horizontalHeader().setSectionResizeMode(
            4, QHeaderView.ResizeMode.Stretch
        )
        self.process_memory_table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeMode.Stretch
        )
        self.process_memory_table.setWordWrap(True)
        self.process_memory_table.verticalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        panel_layout.addWidget(self.process_memory_table)
        layout.addWidget(panel)

        note = QLabel(
            "Uses resident memory (RSS). Purpose and common memory factors "
            "are best-effort guesses based on the process name, not a "
            "diagnosis of its internal memory use. Some protected processes "
            "may not be accessible without elevated permissions. Close "
            "advice is conservative; this page never closes processes."
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()

        self.process_memory_timer = QTimer(self)
        self.process_memory_timer.setInterval(5000)
        self.process_memory_timer.timeout.connect(self.refresh_process_memory)

        scroll_area.setWidget(page)
        return scroll_area

    def refresh_process_memory(self):

        processes, inaccessible_count = get_top_processes_by_memory()
        self.process_memory_table.setRowCount(len(processes))

        for row, process in enumerate(processes):
            values = (
                process["name"],
                str(process["pid"]),
                f'{process["memory_bytes"] / (1024 ** 2):,.1f}',
                f'{process["memory_percent"]:.1f}%',
                process["description"],
                process["close_advice"],
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 2:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight
                        | Qt.AlignmentFlag.AlignVCenter
                    )
                if column in (4, 5):
                    item.setToolTip(value)
                self.process_memory_table.setItem(row, column, item)

        status = (
            f"Showing up to {len(processes)} processes using the most RAM. "
            "Explanations are estimates."
        )
        if inaccessible_count:
            status += (
                f" {inaccessible_count} process(es) could not be read "
                "because access was denied."
            )
        self.process_memory_status.setText(status)

    def format_bytes(self, byte_count):
        try:
            value = float(byte_count)
        except (TypeError, ValueError):
            return "Unknown"

        if value <= 0:
            return "0 GB"

        gb = value / (1024 ** 3)
        if gb >= 1024:
            return f"{gb / 1024:.1f} TB"
        return f"{gb:.1f} GB"

    def format_network_speed(self, bits_per_second):
        try:
            value = float(bits_per_second)
        except (TypeError, ValueError):
            return "Unknown speed"

        if value >= 9223372036854775807:
            return "Unknown speed"
        if value >= 1000000000:
            return f"{value / 1000000000:.1f} Gbps"
        if value >= 1000000:
            return f"{value / 1000000:.0f} Mbps"
        return f"{value:.0f} bps"

    # =================================================
    # BENCHMARK PAGE
    # =================================================

    def create_benchmark_page(self):

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        page = QWidget()
        layout = QVBoxLayout(page)

        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("Benchmarks")
        title.setObjectName("PageTitle")

        subtitle = QLabel(
            "Run focused performance tests for your CPU, GPU, memory, "
            "storage, and network."
        )
        subtitle.setObjectName("Muted")
        subtitle.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(subtitle)

        def create_section(title_text, description=None):
            panel = QFrame()
            panel.setObjectName("Panel")
            panel_layout = QVBoxLayout(panel)
            panel_layout.setContentsMargins(22, 20, 22, 20)
            panel_layout.setSpacing(12)

            heading = QLabel(title_text)
            heading.setObjectName("BenchmarkSectionTitle")
            panel_layout.addWidget(heading)

            if description:
                description_label = QLabel(description)
                description_label.setObjectName("Muted")
                description_label.setWordWrap(True)
                panel_layout.addWidget(description_label)

            return panel, panel_layout

        guide_panel, guide_layout = create_section(
            "HOW TO USE SPEEDBENCH & UNDERSTAND RESULTS"
        )
        guide_intro = QLabel(
            "Check Dashboard and System Specs for an overview of your PC, "
            "and Hardware Monitor for live temperatures. On this page, "
            "choose options in a benchmark section and use its Run button. "
            "History keeps completed tests; Leaderboards compares submitted "
            "sorting results. For fair comparisons, close demanding apps and "
            "keep the same settings and power mode. These focused tests are "
            "indicators, not a single overall PC score."
        )
        guide_intro.setObjectName("Muted")
        guide_intro.setWordWrap(True)
        guide_layout.addWidget(guide_intro)

        guide_items = [
            (
                "CPU sorting",
                "Runs seven sorting algorithms on the selected dataset and "
                "input pattern. Each gets one warm-up and five timed runs; "
                "the median time is shown. Useful for comparing sorting-heavy "
                "work and CPU execution, but not a universal CPU rating."
            ),
            (
                "CPU workloads",
                "Runs integer and floating-point calculations, SHA-256, "
                "compression, and physics-like math. The thread setting "
                "controls how many run concurrently. These resemble parts of "
                "compute, compression, crypto, and simulation workloads."
            ),
            (
                "GPU",
                "OpenCL tests measure compute throughput, selected numeric "
                "precision, GPU memory-copy bandwidth, and shader-style "
                "per-pixel math. They indicate compute capability and driver "
                "support; they do not predict game FPS or rendering speed."
            ),
            (
                "System memory",
                "Writes, copies, and reads an in-memory buffer to estimate "
                "memory bandwidth. This is relevant to moving large data "
                "through RAM, but is not a full memory latency or stability "
                "test."
            ),
            (
                "Storage",
                "Measures sequential reads and writes plus random 4K reads "
                "and writes on the selected drive, including IOPS and "
                "latency. A temporary file is removed afterward. Results "
                "relate to file access, and can vary with caching or "
                "background disk activity."
            ),
            (
                "Network",
                "Transfers data over a loopback connection inside this PC. "
                "It measures local networking overhead, not Wi-Fi, your "
                "router, internet connection, or ISP speed."
            ),
        ]
        guide_grid = QGridLayout()
        guide_grid.setHorizontalSpacing(12)
        guide_grid.setVerticalSpacing(12)
        for index, (item_title, item_description) in enumerate(guide_items):
            item = QFrame()
            item.setObjectName("BenchmarkGuideItem")
            item_layout = QVBoxLayout(item)
            item_layout.setContentsMargins(14, 12, 14, 12)
            item_layout.setSpacing(7)

            item_heading = QLabel(item_title)
            item_heading.setObjectName("BenchmarkHelpTitle")
            item_layout.addWidget(item_heading)

            item_text = QLabel(item_description)
            item_text.setObjectName("Muted")
            item_text.setWordWrap(True)
            item_layout.addWidget(item_text)

            guide_grid.addWidget(item, index // 2, index % 2)
        guide_layout.addLayout(guide_grid)
        layout.addWidget(guide_panel)

        cpu_panel, cpu_layout = create_section(
            "CPU SORTING",
            "Compare sorting algorithms using the same selected datasets."
        )
        dataset_heading = QLabel("Datasets")
        dataset_heading.setObjectName("Muted")
        cpu_layout.addWidget(dataset_heading)
        self.dataset_checkboxes = {}

        dataset_options = [
            ("100,000 numbers (100K)", 100000),
            ("1,000,000 numbers (1M)", 1000000),
            ("10,000,000 numbers (10M)", 10000000)
        ]

        dataset_layout = QVBoxLayout()
        dataset_layout.setSpacing(8)
        for label, size in dataset_options:
            checkbox = QCheckBox(label)
            checkbox.setChecked(True)
            self.dataset_checkboxes[size] = checkbox
            dataset_layout.addWidget(checkbox)
        cpu_layout.addLayout(dataset_layout)

        selection_note = QLabel(
            "All seven algorithms will run on each selected dataset."
        )
        selection_note.setObjectName("Muted")
        selection_note.setWordWrap(True)
        cpu_layout.addWidget(selection_note)

        algorithm_summary = QLabel(
            "Algorithms: Merge Sort, Quick Sort, Heap Sort, std::sort, "
            "Shell Sort, Radix Sort, TimSort"
        )
        algorithm_summary.setObjectName("Muted")
        algorithm_summary.setWordWrap(True)
        cpu_layout.addWidget(algorithm_summary)
        benchmark_method = QLabel(
            "Warm-up: 1 run  |  Repetitions: 5  |  Result: median time"
        )
        benchmark_method.setWordWrap(True)
        cpu_layout.addWidget(benchmark_method)

        pattern_selection = QHBoxLayout()
        pattern_selection.addWidget(QLabel("Input pattern:"))
        self.input_pattern_selector = QComboBox()
        for pattern, label in BENCHMARK_INPUT_PATTERNS:
            self.input_pattern_selector.addItem(label, pattern)
        self.input_pattern_selector.setToolTip(
            "All algorithms receive the same reproducible dataset. "
            "Nearly sorted data starts sorted with about 1% random swaps."
        )
        pattern_selection.addWidget(self.input_pattern_selector, 1)
        pattern_selection.addStretch()
        cpu_layout.addLayout(pattern_selection)

        thread_selection = QHBoxLayout()
        thread_selection.addWidget(QLabel("Threads:"))

        self.thread_count_selector = QComboBox()
        logical_threads = max(
            1,
            min(512, int(self.system_info.get("logical_threads") or 1))
        )

        for thread_count in range(1, logical_threads + 1):
            self.thread_count_selector.addItem(
                self.get_thread_option_label(thread_count),
                thread_count
            )

        thread_selection.addWidget(self.thread_count_selector, 1)
        thread_selection.addStretch()
        cpu_layout.addLayout(thread_selection)

        self.execution_mode_label = QLabel(
            f"Execution mode: {self.get_execution_mode(1)}"
        )
        self.execution_mode_label.setObjectName("Muted")
        cpu_layout.addWidget(self.execution_mode_label)

        self.thread_count_selector.currentIndexChanged.connect(
            self.update_execution_mode_label
        )

        self.benchmark_page_button = QPushButton(
            "Run CPU Sorting Benchmark"
        )
        self.benchmark_page_button.setObjectName("RunButton")
        self.benchmark_page_button.clicked.connect(
            self.run_selected_benchmarks
        )
        cpu_layout.addWidget(self.benchmark_page_button)
        layout.addWidget(cpu_panel)

        gpu_panel, gpu_layout = create_section(
            "GPU",
            "Run compute, precision, memory, and shader tests on a discovered "
            "OpenCL GPU."
        )

        gpu_controls = QHBoxLayout()
        self.gpu_device_selector = QComboBox()
        self.gpu_device_selector.setMinimumWidth(0)
        self.gpu_device_selector.setMinimumContentsLength(24)
        self.gpu_device_selector.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.gpu_device_selector.setPlaceholderText("Discover GPU devices")

        self.discover_gpu_button = QPushButton("Discover GPUs")
        self.discover_gpu_button.clicked.connect(self.discover_gpus)
        self.run_gpu_button = QPushButton("Run GPU Compute Test")
        self.run_gpu_button.clicked.connect(self.start_gpu_benchmark)

        gpu_controls.addWidget(QLabel("Device:"))
        gpu_controls.addWidget(self.gpu_device_selector, 1)
        gpu_layout.addLayout(gpu_controls)

        gpu_action_controls = QHBoxLayout()
        gpu_action_controls.addStretch()
        gpu_action_controls.addWidget(self.discover_gpu_button)
        gpu_action_controls.addWidget(self.run_gpu_button)
        gpu_layout.addLayout(gpu_action_controls)

        gpu_extended_controls = QHBoxLayout()
        self.gpu_precision_selector = QComboBox()
        self.gpu_precision_selector.addItems([
            "FP32",
            "FP16",
            "FP64",
            "INT32",
        ])
        self.run_gpu_precision_button = QPushButton(
            "Run Precision Test"
        )
        self.run_gpu_precision_button.clicked.connect(
            self.start_gpu_precision_benchmark
        )
        self.run_gpu_memory_button = QPushButton("Run GPU Memory Test")
        self.run_gpu_memory_button.clicked.connect(
            self.start_gpu_memory_benchmark
        )
        self.run_gpu_shader_button = QPushButton("Run Shader Test")
        self.run_gpu_shader_button.clicked.connect(
            self.start_gpu_shader_benchmark
        )
        gpu_extended_controls.addWidget(QLabel("Precision:"))
        gpu_extended_controls.addWidget(self.gpu_precision_selector)
        gpu_extended_controls.addWidget(self.run_gpu_precision_button)
        gpu_extended_controls.addStretch()
        gpu_layout.addLayout(gpu_extended_controls)

        gpu_extra_controls = QHBoxLayout()
        gpu_extra_controls.addStretch()
        gpu_extra_controls.addWidget(self.run_gpu_memory_button)
        gpu_extra_controls.addWidget(self.run_gpu_shader_button)
        gpu_layout.addLayout(gpu_extra_controls)
        layout.addWidget(gpu_panel)

        cpu_workload_panel, cpu_workload_layout = create_section(
            "CPU WORKLOADS",
            "Measure integer, floating-point, cryptography, compression, "
            "and physics workloads."
        )
        cpu_workload_controls = QHBoxLayout()
        self.cpu_workload_iterations = QSpinBox()
        self.cpu_workload_iterations.setRange(100_000, 10_000_000)
        self.cpu_workload_iterations.setSingleStep(100_000)
        self.cpu_workload_iterations.setValue(1_000_000)
        self.cpu_workload_iterations.setSuffix(" iterations")
        self.run_cpu_workload_button = QPushButton("Run CPU Workloads")
        self.run_cpu_workload_button.clicked.connect(
            self.start_cpu_workload_benchmark
        )
        cpu_workload_controls.addWidget(QLabel("Workload size:"))
        cpu_workload_controls.addWidget(self.cpu_workload_iterations)
        cpu_workload_controls.addStretch()
        cpu_workload_controls.addWidget(self.run_cpu_workload_button)
        cpu_workload_layout.addLayout(cpu_workload_controls)
        layout.addWidget(cpu_workload_panel)

        memory_panel, memory_layout = create_section(
            "MEMORY",
            "Measure system memory read, write, and copy bandwidth."
        )
        memory_controls = QHBoxLayout()
        self.memory_size_selector = QSpinBox()
        self.memory_size_selector.setRange(16, 1024)
        self.memory_size_selector.setValue(128)
        self.memory_size_selector.setSuffix(" MiB")
        self.run_memory_button = QPushButton("Run Memory Test")
        self.run_memory_button.clicked.connect(
            self.start_memory_benchmark
        )

        memory_controls.addWidget(QLabel("Test size:"))
        memory_controls.addWidget(self.memory_size_selector)
        memory_controls.addStretch()
        memory_controls.addWidget(self.run_memory_button)
        memory_layout.addLayout(memory_controls)
        layout.addWidget(memory_panel)

        storage_panel, storage_layout = create_section(
            "STORAGE",
            "Choose a drive folder. The test creates and removes a temporary "
            "file there."
        )
        storage_location_controls = QHBoxLayout()
        self.storage_directory_input = QLineEdit(str(Path.home()))
        self.storage_directory_input.setReadOnly(True)
        self.storage_directory_input.setPlaceholderText(
            "Choose a drive folder for a temporary test file"
        )
        self.storage_directory_button = QPushButton("Choose Folder")
        self.storage_directory_button.clicked.connect(
            self.choose_storage_directory
        )
        storage_location_controls.addWidget(self.storage_directory_input, 1)
        storage_location_controls.addWidget(self.storage_directory_button)
        storage_layout.addLayout(storage_location_controls)

        storage_controls = QGridLayout()
        storage_controls.setHorizontalSpacing(12)
        storage_controls.setVerticalSpacing(10)
        self.storage_size_selector = QSpinBox()
        self.storage_size_selector.setRange(16, 512)
        self.storage_size_selector.setValue(64)
        self.storage_size_selector.setSuffix(" MiB")
        self.storage_queue_selector = QSpinBox()
        self.storage_queue_selector.setRange(1, 32)
        self.storage_queue_selector.setValue(1)
        self.storage_queue_selector.setPrefix("Queue ")
        self.storage_io_count_selector = QSpinBox()
        self.storage_io_count_selector.setRange(1024, 100_000)
        self.storage_io_count_selector.setSingleStep(1024)
        self.storage_io_count_selector.setValue(4096)
        self.storage_io_count_selector.setSuffix(" 4K I/O")
        self.run_storage_button = QPushButton("Run Storage Test")
        self.run_storage_button.clicked.connect(
            self.start_storage_benchmark
        )
        storage_controls.addWidget(QLabel("Test size:"), 0, 0)
        storage_controls.addWidget(self.storage_size_selector, 0, 1)
        storage_controls.addWidget(QLabel("Queue depth:"), 0, 2)
        storage_controls.addWidget(self.storage_queue_selector, 0, 3)
        storage_controls.addWidget(QLabel("4K I/O count:"), 1, 0)
        storage_controls.addWidget(self.storage_io_count_selector, 1, 1)
        storage_controls.addWidget(self.run_storage_button, 1, 3)
        storage_layout.addLayout(storage_controls)
        layout.addWidget(storage_panel)

        network_panel, network_layout = create_section(
            "NETWORK",
            "Measure loopback transfer performance without using an external "
            "network connection."
        )
        network_controls = QHBoxLayout()
        self.network_size_selector = QSpinBox()
        self.network_size_selector.setRange(1, 256)
        self.network_size_selector.setValue(16)
        self.network_size_selector.setSuffix(" MiB")
        self.run_network_button = QPushButton("Run Loopback Network Test")
        self.run_network_button.clicked.connect(
            self.start_network_benchmark
        )

        network_controls.addWidget(QLabel("Transfer size:"))
        network_controls.addWidget(self.network_size_selector)
        network_controls.addStretch()
        network_controls.addWidget(self.run_network_button)
        network_layout.addLayout(network_controls)
        layout.addWidget(network_panel)

        self.device_benchmark_status = QLabel(
            "GPU testing needs PyOpenCL and an installed OpenCL GPU driver. "
            "Storage tests create and remove a temporary file."
        )
        self.device_benchmark_status.setObjectName("Muted")
        self.device_benchmark_status.setWordWrap(True)
        self.stop_device_benchmark_button = QPushButton(
            "Cancel Running Device Benchmark"
        )
        self.stop_device_benchmark_button.setEnabled(False)
        self.stop_device_benchmark_button.clicked.connect(
            self.stop_running_device_benchmark
        )

        device_history_panel, device_history_layout = create_section(
            "DEVICE BENCHMARK HISTORY"
        )
        device_history_layout.addWidget(self.device_benchmark_status)
        device_history_layout.addWidget(
            self.stop_device_benchmark_button
        )
        self.device_benchmark_table = QTableWidget()
        self.device_benchmark_table.setColumnCount(5)
        self.device_benchmark_table.setHorizontalHeaderLabels([
            "Date", "Device", "Test", "Result", "Drive / Details"
        ])
        self.device_benchmark_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.device_benchmark_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.device_benchmark_table.setMaximumHeight(240)
        device_history_layout.addWidget(self.device_benchmark_table)
        layout.addWidget(device_history_panel)
        self.refresh_device_benchmark_history()
        self.refresh_overall_category_scores()

        # Status panel
        status_panel = QFrame()
        status_panel.setObjectName("Panel")

        status_layout = QVBoxLayout(status_panel)
        status_layout.setContentsMargins(22, 20, 22, 20)
        status_layout.setSpacing(12)

        status_heading = QLabel("BENCHMARK STATUS")
        status_heading.setObjectName("Muted")

        self.benchmark_status = QLabel("Ready")
        self.benchmark_status.setStyleSheet(
            "font-size: 19px; font-weight: bold;"
        )

        self.benchmark_stage = QLabel(
            "Select your datasets and start a benchmark."
        )
        self.benchmark_stage.setObjectName("Muted")
        self.benchmark_stage.setWordWrap(True)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")

        status_layout.addWidget(status_heading)
        status_layout.addWidget(self.benchmark_status)
        status_layout.addWidget(self.benchmark_stage)
        status_layout.addWidget(self.progress_bar)

        layout.addWidget(status_panel)

        self.stop_benchmark_button = QPushButton("Stop Running Benchmark")
        self.stop_benchmark_button.setObjectName("StopButton")
        self.stop_benchmark_button.setEnabled(False)
        self.stop_benchmark_button.clicked.connect(
            self.stop_running_benchmark
        )
        layout.addWidget(self.stop_benchmark_button)

        # Online upload button
        self.upload_results_button = QPushButton(
            "Upload Results to Online Leaderboard"
        )

        self.upload_results_button.setObjectName("UploadButton")
        self.upload_results_button.setEnabled(False)

        self.upload_results_button.setToolTip(
            "Complete a benchmark before uploading its results."
        )

        self.upload_results_button.clicked.connect(
            self.upload_benchmark_results
        )

        layout.addWidget(self.upload_results_button)

        self.export_report_button = QPushButton("Export HTML Benchmark Report")
        self.export_report_button.clicked.connect(
            self.export_html_benchmark_report
        )
        layout.addWidget(self.export_report_button)

        # C++ sorting visualization
        visualization_panel = QFrame()
        visualization_panel.setObjectName("Panel")

        visualization_layout = QVBoxLayout(visualization_panel)
        visualization_layout.setContentsMargins(22, 20, 22, 20)
        visualization_layout.setSpacing(12)

        visualization_heading = QLabel("SORTING VISUALIZATION")
        visualization_heading.setObjectName("Muted")

        visualization_description = QLabel(
            "After a benchmark completes, generate a separate C++ "
            "operation trace for one algorithm and dataset."
        )
        visualization_description.setWordWrap(True)
        visualization_description.setObjectName("Muted")

        visualization_controls = QHBoxLayout()

        self.visualization_algorithm_selector = QComboBox()
        self.visualization_algorithm_selector.addItems(self.algorithms)

        self.visualization_dataset_selector = QComboBox()
        self.visualization_dataset_selector.addItem("100K", 100000)
        self.visualization_dataset_selector.addItem("1M", 1000000)
        self.visualization_dataset_selector.addItem("10M", 10000000)
        self.visualization_dataset_selector.setEnabled(False)

        visualization_controls.addWidget(QLabel("Algorithm:"))
        visualization_controls.addWidget(
            self.visualization_algorithm_selector
        )
        visualization_controls.addSpacing(12)
        visualization_controls.addWidget(QLabel("Dataset:"))
        visualization_controls.addWidget(
            self.visualization_dataset_selector
        )

        self.generate_visualization_button = QPushButton(
            "Generate & Open Visualization"
        )
        self.generate_visualization_button.setObjectName("RunButton")
        self.generate_visualization_button.setEnabled(False)
        self.generate_visualization_button.clicked.connect(
            self.generate_selected_visualization
        )

        self.visualization_status_label = QLabel(
            "Complete a benchmark to enable visualization."
        )
        self.visualization_status_label.setObjectName("Muted")
        self.visualization_status_label.setWordWrap(True)

        std_sort_note = QLabel(
            "Note: std::sort uses a progressive sorted-output demonstration; "
            "it does not expose its internal operations."
        )
        std_sort_note.setObjectName("Muted")
        std_sort_note.setWordWrap(True)

        visualization_layout.addWidget(visualization_heading)
        visualization_layout.addWidget(visualization_description)
        visualization_layout.addLayout(visualization_controls)
        visualization_layout.addWidget(
            self.generate_visualization_button
        )
        visualization_layout.addWidget(self.visualization_status_label)
        visualization_layout.addWidget(std_sort_note)

        layout.addWidget(visualization_panel)

        # Live console
        console_panel = QFrame()
        console_panel.setObjectName("Panel")

        console_layout = QVBoxLayout(console_panel)
        console_layout.setContentsMargins(22, 20, 22, 20)
        console_layout.setSpacing(12)

        console_heading = QLabel("LIVE ENGINE OUTPUT")
        console_heading.setObjectName("Muted")

        self.benchmark_console = QTextEdit()
        self.benchmark_console.setReadOnly(True)
        self.benchmark_console.setMinimumHeight(260)

        self.benchmark_console.setPlaceholderText(
            "Benchmark engine output will appear here..."
        )

        console_layout.addWidget(console_heading)
        console_layout.addWidget(self.benchmark_console)

        layout.addWidget(console_panel)

        # Results table
        results_panel = QFrame()
        results_panel.setObjectName("Panel")

        results_layout = QVBoxLayout(results_panel)
        results_layout.setContentsMargins(22, 20, 22, 20)

        results_heading = QLabel("SESSION RESULTS")
        results_heading.setObjectName("Muted")

        results_layout.addWidget(results_heading)

        self.benchmark_results_table = QTableWidget()
        self.benchmark_results_table.setColumnCount(3)

        self.benchmark_results_table.setHorizontalHeaderLabels([
            "Dataset",
            "Algorithm",
            "Median Time"
        ])

        self.benchmark_results_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.benchmark_results_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.benchmark_results_table.setAlternatingRowColors(True)

        results_layout.addWidget(self.benchmark_results_table)

        layout.addWidget(results_panel)
        layout.addStretch()

        scroll_area.setWidget(page)

        return scroll_area

    # =================================================
    # CPU STRESS TEST PAGE
    # =================================================

    def create_stress_test_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)

        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("CPU Stress Test")
        title.setObjectName("PageTitle")

        subtitle = QLabel(
            "Run a sustained CPU workload for a chosen duration or until "
            "you stop it."
        )
        subtitle.setObjectName("Muted")

        layout.addWidget(title)
        layout.addWidget(subtitle)

        warning = QLabel(
            "This test places a sustained load on the selected CPU threads. "
            "Use it only with adequate cooling, stay nearby, and stop if "
            "temperatures become high, fans behave abnormally, or the system "
            "becomes unstable. SpeedBench does not monitor CPU temperature. "
            "Timed tests are limited to 24 hours; unlimited tests continue "
            "until you press Stop."
        )
        warning.setWordWrap(True)
        warning.setStyleSheet(
            "color: #F1B95B; font-weight: bold;"
        )

        warning_panel = QFrame()
        warning_panel.setObjectName("Panel")
        warning_layout = QVBoxLayout(warning_panel)
        warning_layout.setContentsMargins(22, 18, 22, 18)
        warning_layout.addWidget(warning)

        layout.addWidget(warning_panel)

        config_panel = QFrame()
        config_panel.setObjectName("Panel")
        config_layout = QVBoxLayout(config_panel)
        config_layout.setContentsMargins(22, 20, 22, 20)
        config_layout.setSpacing(14)

        config_heading = QLabel("STRESS TEST CONFIGURATION")
        config_heading.setObjectName("Muted")
        config_layout.addWidget(config_heading)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Duration (max 24 hours):"))

        self.stress_duration_selector = QSpinBox()
        self.stress_duration_selector.setRange(1, 86400)
        self.stress_duration_selector.setToolTip(
            "Set a timed run from 1 second up to 24 hours."
        )
        self.stress_duration_selector.setValue(
            self.stress_duration_seconds
        )
        self.stress_duration_selector.setSuffix(" seconds")
        controls.addWidget(self.stress_duration_selector)
        self.stress_unlimited_checkbox = QCheckBox("Unlimited")
        self.stress_unlimited_checkbox.toggled.connect(
            self.update_stress_duration_controls
        )
        controls.addWidget(self.stress_unlimited_checkbox)
        controls.addSpacing(20)
        controls.addWidget(QLabel("CPU threads:"))

        self.stress_thread_selector = QComboBox()
        logical_threads = max(
            1,
            min(512, int(self.system_info.get("logical_threads") or 1))
        )

        for thread_count in range(1, logical_threads + 1):
            self.stress_thread_selector.addItem(
                self.get_thread_option_label(thread_count),
                thread_count
            )

        controls.addWidget(self.stress_thread_selector)
        controls.addStretch()
        config_layout.addLayout(controls)
        layout.addWidget(config_panel)

        status_panel = QFrame()
        status_panel.setObjectName("Panel")
        status_layout = QVBoxLayout(status_panel)
        status_layout.setContentsMargins(22, 20, 22, 20)
        status_layout.setSpacing(12)

        status_heading = QLabel("TEST STATUS")
        status_heading.setObjectName("Muted")

        self.stress_status_label = QLabel("Ready")
        self.stress_status_label.setStyleSheet(
            "font-size: 19px; font-weight: bold;"
        )

        self.stress_progress = QProgressBar()
        self.stress_progress.setRange(0, self.stress_duration_seconds)
        self.stress_progress.setValue(0)
        self.stress_progress.setFormat("%v / %m sec")

        self.stress_duration_selector.valueChanged.connect(
            self.update_stress_duration_controls
        )

        status_layout.addWidget(status_heading)
        status_layout.addWidget(self.stress_status_label)
        status_layout.addWidget(self.stress_progress)
        self.stress_sensor_label = QLabel(
            "Temperature sensors: waiting for a live reading."
        )
        self.stress_sensor_label.setObjectName("Muted")
        self.stress_sensor_label.setWordWrap(True)
        status_layout.addWidget(self.stress_sensor_label)
        layout.addWidget(status_panel)

        buttons = QHBoxLayout()

        self.stress_start_button = QPushButton("Start CPU Stress Test")
        self.stress_start_button.setObjectName("RunButton")
        self.stress_start_button.clicked.connect(
            self.start_stress_test
        )

        self.stress_stop_button = QPushButton("Stop Stress Test")
        self.stress_stop_button.setObjectName("StopButton")
        self.stress_stop_button.setEnabled(False)
        self.stress_stop_button.clicked.connect(
            self.stop_stress_test
        )

        buttons.addWidget(self.stress_start_button)
        buttons.addWidget(self.stress_stop_button)
        layout.addLayout(buttons)
        layout.addStretch()

        return page

    # =================================================
    # BENCHMARK START
    # =================================================

    def get_stress_sensor_summary(self):
        summary = {}
        for category in ("CPU", "GPU", "Drive", "RAM"):
            table = self.hardware_sensor_tables.get(category)
            if table is None:
                continue
            readings = []
            for row in range(table.rowCount()):
                hardware_item = table.item(row, 0)
                name_item = table.item(row, 1)
                value_item = table.item(row, 2)
                if hardware_item and name_item and value_item:
                    readings.append(
                        "{} / {}: {}".format(
                            hardware_item.text(),
                            name_item.text(),
                            value_item.text(),
                        )
                    )
            if readings:
                summary[category] = "; ".join(readings)
        return summary

    def refresh_stress_sensor_summary(self):
        if not hasattr(self, "stress_sensor_label"):
            return
        summary = self.get_stress_sensor_summary()
        if not summary:
            self.stress_sensor_label.setText(
                "Temperature sensors: no readings available."
            )
            return
        cpu = summary.get("CPU")
        gpu = summary.get("GPU")
        parts = []
        if cpu:
            parts.append("CPU: " + cpu)
        if gpu:
            parts.append("GPU: " + gpu)
        self.stress_sensor_label.setText(
            "Live sensors — " + " | ".join(parts)
            if parts
            else "Live sensors — " + "; ".join(summary.values())
        )

    def update_stress_duration_controls(self):

        unlimited = self.stress_unlimited_checkbox.isChecked()
        self.stress_duration_selector.setEnabled(not unlimited)

        if unlimited:
            if self.benchmark_runner.is_stress_running():
                self.stress_progress.setRange(0, 0)
            else:
                self.stress_progress.setRange(0, 100)
                self.stress_progress.setValue(0)
            self.stress_progress.setFormat("Unlimited")
        else:
            duration = self.stress_duration_selector.value()
            self.stress_progress.setRange(0, duration)
            self.stress_progress.setFormat("%v / %m sec")

    def start_stress_test(self):

        if not self.system_info_ready:
            QMessageBox.information(
                self,
                "System Information Loading",
                "Wait for system detection to finish before starting a "
                "CPU stress test.",
            )
            return

        if self.benchmark_runner.is_running():
            QMessageBox.warning(
                self,
                "Benchmark Running",
                "Wait for the current benchmark to finish before starting "
                "a CPU stress test."
            )
            return

        if self.benchmark_runner.is_visualization_running():
            QMessageBox.warning(
                self,
                "Visualization Running",
                "Wait for the current visualization to finish before "
                "starting a CPU stress test."
            )
            return

        self.stress_duration_seconds = (
            None
            if self.stress_unlimited_checkbox.isChecked()
            else self.stress_duration_selector.value()
        )
        thread_count = int(
            self.stress_thread_selector.currentData()
        )
        self.stress_stop_requested = False
        self.close_after_stress = False
        self.stress_output_buffer = ""
        if self.stress_duration_seconds is None:
            self.stress_progress.setRange(0, 0)
            self.stress_progress.setFormat("Unlimited")
        else:
            self.stress_progress.setRange(
                0,
                self.stress_duration_seconds
            )
            self.stress_progress.setFormat("%v / %m sec")
        self.stress_progress.setValue(0)
        self.stress_status_label.setText("Starting...")
        self.stress_duration_selector.setEnabled(False)
        self.stress_unlimited_checkbox.setEnabled(False)
        self.stress_thread_selector.setEnabled(False)
        self.stress_start_button.setEnabled(False)
        self.stress_start_button.setText("Stress Test Running...")
        self.stress_stop_button.setEnabled(True)

        try:
            self.benchmark_runner.start_stress_test(
                self.stress_duration_seconds,
                thread_count
            )
            self.refresh_stress_sensor_summary()
            self.stress_sensor_timer.start()
        except Exception as error:
            self.reset_stress_controls()
            self.stress_status_label.setText("Failed to start")
            QMessageBox.critical(
                self,
                "CPU Stress Test Error",
                str(error)
            )

    def stop_stress_test(self):

        if not self.benchmark_runner.is_stress_running():
            return

        self.stress_stop_requested = True
        self.stress_status_label.setText("Stopping...")
        self.stress_stop_button.setEnabled(False)
        self.benchmark_runner.stop_stress_test()

    def handle_stress_output(self, text):

        self.stress_output_buffer += text
        lines = self.stress_output_buffer.splitlines(keepends=True)
        self.stress_output_buffer = ""

        for line in lines:
            if not line.endswith(("\n", "\r")):
                self.stress_output_buffer = line
                continue

            parts = line.strip().split()

            if len(parts) != 2 or parts[0] != "STRESS_PROGRESS":
                continue

            try:
                elapsed = int(parts[1])
            except ValueError:
                continue

            self.stress_progress.setValue(elapsed)
            self.stress_status_label.setText(
                "Running — elapsed "
                f"{self.format_duration(elapsed)}"
                if self.stress_duration_seconds is None
                else (
                    f"Running — {self.format_duration(elapsed)} / "
                    f"{self.format_duration(self.stress_duration_seconds)}"
                )
            )

    def handle_stress_finished(self, success, exit_code):

        was_stopped = self.stress_stop_requested
        self.reset_stress_controls()

        if was_stopped:
            self.stress_status_label.setText("Stopped")
            self.close_after_stress_if_requested()
            return

        if success:
            if self.stress_duration_seconds is None:
                self.stress_status_label.setText(
                    "Completed — unlimited run ended"
                )
            else:
                self.stress_progress.setRange(
                    0,
                    self.stress_duration_seconds
                )
                self.stress_progress.setValue(
                    self.stress_duration_seconds
                )
                self.stress_status_label.setText(
                    "Completed — "
                    f"{self.format_duration(self.stress_duration_seconds)}"
                )
            return

        self.stress_status_label.setText("Failed")
        if self.close_after_stress:
            self.close_after_stress_if_requested()
            return
        QMessageBox.critical(
            self,
            "CPU Stress Test Failed",
            f"The stress-test engine exited with code {exit_code}."
        )

    def stress_process_error(self, error):
        if error != self.benchmark_runner.stress_process.ProcessError.FailedToStart:
            return

        self.reset_stress_controls()
        self.stress_status_label.setText("Failed to start")
        if self.close_after_stress:
            self.close_after_stress_if_requested()
            return

        QMessageBox.critical(
            self,
            "CPU Stress Test Error",
            self.benchmark_runner.stress_process.errorString(),
        )

    def close_after_stress_if_requested(self):
        if not self.close_after_stress:
            return

        self.close_after_stress = False
        QTimer.singleShot(0, self.close)

    def reset_stress_controls(self):

        self.stress_sensor_timer.stop()
        self.stress_duration_selector.setEnabled(
            not self.stress_unlimited_checkbox.isChecked()
        )
        self.stress_unlimited_checkbox.setEnabled(True)
        self.stress_thread_selector.setEnabled(True)
        self.stress_start_button.setEnabled(True)
        self.stress_start_button.setText("Start CPU Stress Test")
        self.stress_stop_button.setEnabled(False)
        self.update_stress_duration_controls()

    @staticmethod
    def format_duration(duration_seconds):

        hours, remainder = divmod(duration_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours:02}:{minutes:02}:{seconds:02}"
        return f"{minutes:02}:{seconds:02}"

    def discover_gpus(self):
        if (
            self.gpu_discovery_worker is not None
            and self.gpu_discovery_worker.isRunning()
        ):
            return

        self.discover_gpu_button.setEnabled(False)
        self.discover_gpu_button.setText("Discovering...")
        self.gpu_device_selector.clear()
        self.device_benchmark_status.setText(
            "Looking for OpenCL GPU devices..."
        )
        worker = DeviceBenchmarkWorker(
            "GPU Discovery",
            get_gpu_devices,
            self,
        )
        worker.completed.connect(self.gpu_discovery_completed)
        worker.failed.connect(self.gpu_discovery_failed)
        worker.finished.connect(self.gpu_discovery_finished)
        worker.finished.connect(worker.deleteLater)
        self.gpu_discovery_worker = worker
        worker.start()

    def gpu_discovery_completed(self, benchmark_type, devices):
        self.gpu_device_selector.clear()
        for gpu in devices:
            self.gpu_device_selector.addItem(
                f'{gpu["vendor"]} {gpu["name"]} '
                f'({gpu["memory_bytes"] / (1024 ** 3):.1f} GiB)',
                gpu["device"]
            )

        if devices:
            self.device_benchmark_status.setText(
                f"Found {len(devices)} OpenCL GPU device(s)."
            )
        else:
            self.device_benchmark_status.setText(
                "No OpenCL GPU found. Install PyOpenCL and your GPU "
                "vendor's OpenCL driver to enable GPU tests."
            )

    def gpu_discovery_failed(self, benchmark_type, message):
        self.gpu_device_selector.clear()
        self.device_benchmark_status.setText(message)

    def gpu_discovery_finished(self):
        self.gpu_discovery_worker = None
        self.discover_gpu_button.setEnabled(True)
        self.discover_gpu_button.setText("Discover GPUs")
        self.startup_gpu_discovery_complete = True
        self.check_startup_ready()
        if self.close_after_gpu_discovery:
            self.close_after_gpu_discovery = False
            QTimer.singleShot(0, self.close)

    def gpu_discovery_startup_timeout(self):
        if self.startup_gpu_discovery_complete:
            return

        self.device_benchmark_status.setText(
            "GPU discovery is taking longer than expected; it will "
            "continue in the background."
        )
        self.startup_gpu_discovery_complete = True
        self.check_startup_ready()

    def choose_storage_directory(self):

        directory = QFileDialog.getExistingDirectory(
            self,
            "Choose a drive folder to test",
            self.storage_directory_input.text()
        )
        if directory:
            self.storage_directory_input.setText(directory)

    def start_gpu_benchmark(self):

        device = self.gpu_device_selector.currentData()
        if device is None:
            QMessageBox.information(
                self,
                "No GPU Selected",
                "Discover and select an OpenCL GPU first."
            )
            return

        self.run_gpu_button.setEnabled(False)
        self.device_benchmark_status.setText(
            "Running GPU compute benchmark..."
        )
        self.start_device_benchmark(
            "GPU",
            lambda: run_gpu_benchmark(device)
        )

    def start_gpu_precision_benchmark(self):
        device = self.gpu_device_selector.currentData()
        if device is None:
            QMessageBox.information(
                self,
                "No GPU Selected",
                "Discover and select an OpenCL GPU first.",
            )
            return
        precision = self.gpu_precision_selector.currentText()
        self.run_gpu_precision_button.setEnabled(False)
        self.device_benchmark_status.setText(
            f"Running {precision} GPU precision benchmark..."
        )
        self.start_device_benchmark(
            "GPU Precision",
            lambda: run_gpu_precision_benchmark(device, precision),
        )

    def start_gpu_memory_benchmark(self):
        device = self.gpu_device_selector.currentData()
        if device is None:
            QMessageBox.information(
                self,
                "No GPU Selected",
                "Discover and select an OpenCL GPU first.",
            )
            return
        self.run_gpu_memory_button.setEnabled(False)
        self.device_benchmark_status.setText(
            "Running GPU memory bandwidth benchmark..."
        )
        self.start_device_benchmark(
            "GPU Memory",
            lambda: run_gpu_memory_benchmark(device),
        )

    def start_gpu_shader_benchmark(self):
        device = self.gpu_device_selector.currentData()
        if device is None:
            QMessageBox.information(
                self,
                "No GPU Selected",
                "Discover and select an OpenCL GPU first.",
            )
            return
        self.run_gpu_shader_button.setEnabled(False)
        self.device_benchmark_status.setText(
            "Running GPU shader benchmark..."
        )
        self.start_device_benchmark(
            "GPU Shader",
            lambda: run_gpu_shader_benchmark(device),
        )

    def start_storage_benchmark(self):

        directory = self.storage_directory_input.text().strip()
        size_mib = self.storage_size_selector.value()
        queue_depth = self.storage_queue_selector.value()
        random_io_count = self.storage_io_count_selector.value()
        self.run_storage_button.setEnabled(False)
        self.device_benchmark_status.setText(
            f"Running {size_mib} MiB storage benchmark in {directory} "
            f"with queue depth {queue_depth}..."
        )
        self.start_device_benchmark(
            "Storage",
            lambda: run_storage_benchmark(
                directory,
                size_mib,
                random_io_count=random_io_count,
                queue_depth=queue_depth,
            )
        )

    def start_memory_benchmark(self):

        size_mib = self.memory_size_selector.value()
        self.run_memory_button.setEnabled(False)
        self.device_benchmark_status.setText(
            f"Running {size_mib} MiB memory bandwidth benchmark..."
        )
        self.start_device_benchmark(
            "Memory",
            lambda: run_memory_benchmark(size_mib)
        )

    def start_network_benchmark(self):

        size_mib = self.network_size_selector.value()
        self.run_network_button.setEnabled(False)
        self.device_benchmark_status.setText(
            f"Running {size_mib} MiB loopback network benchmark..."
        )
        self.start_device_benchmark(
            "Network",
            lambda: run_network_benchmark(size_mib)
        )

    def start_cpu_workload_benchmark(self):
        iterations = self.cpu_workload_iterations.value()
        thread_count = self.thread_count_selector.currentData()
        self.run_cpu_workload_button.setEnabled(False)
        self.device_benchmark_status.setText(
            f"Running integer, floating, crypto, compression, and "
            f"physics workloads..."
        )
        self.start_device_benchmark(
            "CPU Workloads",
            lambda: run_cpu_workload_benchmark(
                iterations,
                thread_count,
            ),
        )

    def stop_running_device_benchmark(self):
        for worker in list(self.device_workers):
            worker.requestInterruption()
        self.stop_device_benchmark_button.setEnabled(False)
        self.device_benchmark_status.setText(
            "Cancelling the running device benchmark..."
        )

    def start_device_benchmark(self, benchmark_type, benchmark):

        self.stop_device_benchmark_button.setEnabled(True)
        worker = DeviceBenchmarkWorker(benchmark_type, benchmark, self)
        worker.completed.connect(self.device_benchmark_completed)
        worker.failed.connect(self.device_benchmark_failed)
        worker.finished.connect(
            lambda current=worker: self.cleanup_device_worker(current)
        )
        self.device_workers.append(worker)
        worker.start()

    def cleanup_device_worker(self, worker):

        if worker in self.device_workers:
            self.device_workers.remove(worker)
        worker.deleteLater()

    def device_benchmark_completed(self, benchmark_type, result):

        self.stop_device_benchmark_button.setEnabled(False)
        if benchmark_type == "GPU":
            device_name = result["device_name"]
            location = ""
            self.database.save_device_benchmark(
                device_type="GPU",
                device_name=device_name,
                location=location,
                metric_one_name="GFLOPS",
                metric_one_value=result["gflops"],
                metric_two_name="Duration (ms)",
                metric_two_value=result["duration_ms"],
                details=(
                    f'{result["item_count"]:,} work items, '
                    f'{result["rounds"]} FMA rounds'
                )
            )
            self.device_benchmark_status.setText(
                f'{device_name}: {result["gflops"]:.2f} GFLOPS '
                f'({result["duration_ms"]:.2f} ms)'
            )
            self.run_gpu_button.setEnabled(True)
        elif benchmark_type == "GPU Precision":
            self.database.save_device_benchmark(
                device_type="GPU",
                device_name=result["device_name"],
                location="",
                metric_one_name=result["score_name"],
                metric_one_value=result["score"],
                metric_two_name="Duration (ms)",
                metric_two_value=result["duration_ms"],
                details=(
                    f'{result["precision"]} precision; '
                    f'{result["item_count"]:,} work items; '
                    f'{result["rounds"]} rounds'
                ),
            )
            self.device_benchmark_status.setText(
                f'{result["device_name"]}: {result["precision"]} '
                f'{result["score"]:.2f} {result["score_name"]} '
                f'({result["duration_ms"]:.2f} ms)'
            )
            self.run_gpu_precision_button.setEnabled(True)
        elif benchmark_type == "GPU Memory":
            self.database.save_device_benchmark(
                device_type="GPU",
                device_name=result["device_name"],
                location="",
                metric_one_name="Memory MiB/s",
                metric_one_value=result["bandwidth_mib_s"],
                metric_two_name="Duration (ms)",
                metric_two_value=result["duration_ms"],
                details=f'{result["size_mib"]} MiB GPU memory copy',
            )
            self.device_benchmark_status.setText(
                f'{result["device_name"]}: GPU memory copy '
                f'{result["bandwidth_mib_s"]:,.1f} MiB/s '
                f'({result["duration_ms"]:.2f} ms)'
            )
            self.run_gpu_memory_button.setEnabled(True)
        elif benchmark_type == "GPU Shader":
            self.database.save_device_benchmark(
                device_type="GPU",
                device_name=result["device_name"],
                location="",
                metric_one_name="Shader score",
                metric_one_value=result["score"],
                metric_two_name="Duration (ms)",
                metric_two_value=result["duration_ms"],
                details=(
                    f'{result["width"]}x{result["height"]} shader workload'
                ),
            )
            self.device_benchmark_status.setText(
                f'{result["device_name"]}: shader {result["score"]:,.1f} '
                f'({result["duration_ms"]:.2f} ms)'
            )
            self.run_gpu_shader_button.setEnabled(True)
        elif benchmark_type == "CPU Workloads":
            self.database.save_device_benchmark(
                device_type="CPU",
                device_name=platform.processor() or "System CPU",
                location="",
                metric_one_name="Integer Mops/s",
                metric_one_value=result["integer_score"],
                metric_two_name="Floating Mops/s",
                metric_two_value=result["floating_score"],
                details=(
                    f'{result["iterations"]:,} iterations; '
                    f'{result["thread_count"]} workload threads; '
                    f'crypto {result["crypto_mib_s"]:,.1f} MiB/s; '
                    f'compression {result["compression_mib_s"]:,.1f} MiB/s; '
                    f'physics {result["physics_score"]:,.1f} Mops/s'
                ),
            )
            self.device_benchmark_status.setText(
                f'CPU workloads: integer {result["integer_score"]:,.1f} Mops/s, '
                f'floating {result["floating_score"]:,.1f} Mops/s, '
                f'crypto {result["crypto_mib_s"]:,.1f} MiB/s, '
                f'compression {result["compression_mib_s"]:,.1f} MiB/s, '
                f'physics {result["physics_score"]:,.1f} Mops/s'
            )
            self.run_cpu_workload_button.setEnabled(True)
        elif benchmark_type == "Storage":
            directory = result["directory"]
            device_name = Path(directory).anchor or directory
            self.database.save_device_benchmark(
                device_type="Storage",
                device_name=device_name,
                location=directory,
                metric_one_name="Write MiB/s",
                metric_one_value=result["write_mib_s"],
                metric_two_name="Read MiB/s",
                metric_two_value=result["read_mib_s"],
                details=(
                    f'{result["size_mib"]} MiB temporary file; '
                    f'queue depth {result["queue_depth"]}; '
                    f'{result["random_io_count"]:,} 4K I/O; '
                    f'random read {result["random_read_iops"]:,.0f} IOPS '
                    f'(p95 {result["random_read_latency_p95_ms"]:.3f} ms), '
                    f'random write {result["random_write_iops"]:,.0f} IOPS '
                    f'(p95 {result["random_write_latency_p95_ms"]:.3f} ms)'
                )
            )
            self.device_benchmark_status.setText(
                f'{directory}: write {result["write_mib_s"]:.1f} MiB/s, '
                f'read {result["read_mib_s"]:.1f} MiB/s. '
                f'4K random read {result["random_read_iops"]:,.0f} IOPS '
                f'(p95 {result["random_read_latency_p95_ms"]:.3f} ms), '
                f'random write {result["random_write_iops"]:,.0f} IOPS '
                f'(p95 {result["random_write_latency_p95_ms"]:.3f} ms), '
                f'queue depth {result["queue_depth"]}. '
                "Temporary test file removed."
            )
            self.run_storage_button.setEnabled(True)
        elif benchmark_type == "Memory":
            self.database.save_device_benchmark(
                device_type="Memory",
                device_name="System Memory",
                location="",
                metric_one_name="Copy MiB/s",
                metric_one_value=result["copy_mib_s"],
                metric_two_name="Write MiB/s",
                metric_two_value=result["write_mib_s"],
                details=(
                    f'{result["size_mib"]} MiB, '
                    f'{result["repetitions"]} repetitions'
                )
            )
            self.device_benchmark_status.setText(
                f'Memory: copy {result["copy_mib_s"]:.1f} MiB/s, '
                f'write {result["write_mib_s"]:.1f} MiB/s, '
                f'sampled read {result["read_mib_s"]:.1f} MiB/s'
            )
            self.run_memory_button.setEnabled(True)
        elif benchmark_type == "Network":
            self.database.save_device_benchmark(
                device_type="Network",
                device_name="Loopback",
                location="127.0.0.1",
                metric_one_name="Mbps",
                metric_one_value=result["mbps"],
                metric_two_name="Duration (ms)",
                metric_two_value=result["duration_ms"],
                details=f'{result["size_mib"]} MiB TCP transfer'
            )
            self.device_benchmark_status.setText(
                f'Loopback network: {result["mbps"]:.1f} Mbps '
                f'({result["duration_ms"]:.1f} ms)'
            )
            self.run_network_button.setEnabled(True)

        self.refresh_device_benchmark_history()

    def device_benchmark_failed(self, benchmark_type, message):

        self.stop_device_benchmark_button.setEnabled(False)
        if message == "Cancelled":
            self.device_benchmark_status.setText(
                f"{benchmark_type} benchmark cancelled."
            )
            return
        if benchmark_type == "GPU":
            self.run_gpu_button.setEnabled(True)
        elif benchmark_type == "GPU Precision":
            self.run_gpu_precision_button.setEnabled(True)
        elif benchmark_type == "GPU Memory":
            self.run_gpu_memory_button.setEnabled(True)
        elif benchmark_type == "GPU Shader":
            self.run_gpu_shader_button.setEnabled(True)
        elif benchmark_type == "Storage":
            self.run_storage_button.setEnabled(True)
        elif benchmark_type == "Memory":
            self.run_memory_button.setEnabled(True)
        elif benchmark_type == "Network":
            self.run_network_button.setEnabled(True)
        elif benchmark_type == "CPU Workloads":
            self.run_cpu_workload_button.setEnabled(True)
        self.device_benchmark_status.setText(
            f"{benchmark_type} benchmark failed: {message}"
        )
        QMessageBox.warning(
            self,
            f"{benchmark_type} Benchmark Failed",
            message
        )

    def refresh_device_benchmark_history(self):

        results = self.database.get_device_benchmarks()[:10]
        self.device_benchmark_table.setRowCount(len(results))
        for row, result in enumerate(results):
            date = result["benchmark_date"].replace("T", " ")
            metric_one = (
                f'{result["metric_one_value"]:.2f} '
                f'{result["metric_one_name"]}'
            )
            if result["metric_two_name"]:
                metric_one += (
                    f' | {result["metric_two_value"]:.2f} '
                    f'{result["metric_two_name"]}'
                )
            values = [
                date,
                result["device_name"],
                result["device_type"],
                metric_one,
                result["location"] or result["details"]
            ]
            for column, value in enumerate(values):
                self.device_benchmark_table.setItem(
                    row,
                    column,
                    QTableWidgetItem(str(value))
                )

    def run_all_benchmarks(self):

        self.start_benchmark(self.dataset_sizes)

    def run_selected_benchmarks(self):

        selected = [
            size
            for size, checkbox in self.dataset_checkboxes.items()
            if checkbox.isChecked()
        ]

        if not selected:

            QMessageBox.warning(
                self,
                "No Datasets Selected",
                "Select at least one dataset size."
            )

            return

        self.start_benchmark(selected)

    def start_benchmark(self, dataset_sizes):

        if not self.system_info_ready:
            QMessageBox.information(
                self,
                "System Information Loading",
                "Wait for system detection to finish before starting a "
                "CPU benchmark.",
            )
            return

        if self.benchmark_runner.is_running():
            return

        if self.benchmark_runner.is_stress_running():
            QMessageBox.warning(
                self,
                "CPU Stress Test Running",
                "Stop the CPU stress test before starting a benchmark."
            )
            return

        if self.benchmark_runner.is_visualization_running():
            QMessageBox.warning(
                self,
                "Visualization Running",
                "Wait for the current visualization trace to finish "
                "before starting another benchmark."
            )
            return

        self.current_datasets = list(dataset_sizes)
        self.current_input_pattern = str(
            self.input_pattern_selector.currentData()
        )
        self.last_benchmark_input_pattern = self.current_input_pattern
        thread_count = self.thread_count_selector.currentData()
        self.current_thread_count = int(thread_count)

        self.completed_stages = 0
        self.total_stages = len(dataset_sizes) * len(self.algorithms)
        self.benchmark_cancel_requested = False

        self.current_dataset = None
        self.current_algorithm = None

        self.last_benchmark_results = None
        self.last_submission_id = None
        self.last_benchmark_thread_count = None
        self.visualization_trace_path = None

        self.pending_visualization_algorithm = None
        self.pending_visualization_dataset = None

        self.generate_visualization_button.setEnabled(False)
        self.generate_visualization_button.setText(
            "Generate & Open Visualization"
        )
        self.visualization_dataset_selector.setEnabled(False)
        self.visualization_status_label.setText(
            "Visualization will be available after the benchmark completes."
        )

        self.upload_results_button.setEnabled(False)
        self.upload_results_button.setText(
            "Upload Results to Online Leaderboard"
        )
        self.upload_results_button.setToolTip(
            "Complete a benchmark before uploading its results."
        )

        self.progress_bar.setValue(0)

        self.benchmark_console.clear()
        self.benchmark_results_table.setRowCount(0)

        self.benchmark_status.setText("Running")
        self.benchmark_stage.setText(
            "Starting benchmark engine..."
        )

        self.benchmark_page_button.setEnabled(False)
        self.benchmark_page_button.setText("Benchmark Running...")
        self.thread_count_selector.setEnabled(False)
        self.input_pattern_selector.setEnabled(False)

        self.run_button.setEnabled(False)
        self.run_button.setText("Benchmark Running...")

        try:

            self.benchmark_runner.start(
                dataset_sizes,
                thread_count=self.current_thread_count,
                input_pattern=self.current_input_pattern,
            )
            self.benchmark_hang_timer.start(
                10 * 60 * 1000
            )

        except Exception as error:

            self.reset_benchmark_controls()

            self.benchmark_status.setText("Failed")

            QMessageBox.critical(
                self,
                "Benchmark Error",
                str(error)
            )

    # =================================================
    # C++ VISUALIZATION
    # =================================================

    def generate_selected_visualization(self):

        if self.benchmark_runner.is_stress_running():
            QMessageBox.warning(
                self,
                "CPU Stress Test Running",
                "Stop the CPU stress test before generating a visualization."
            )
            return

        if not self.last_benchmark_results:
            QMessageBox.warning(
                self,
                "No Completed Benchmark",
                "Complete a benchmark before generating a visualization."
            )
            return

        algorithm_name = (
            self.visualization_algorithm_selector.currentText()
        )

        dataset_size = (
            self.visualization_dataset_selector.currentData()
        )

        if dataset_size not in self.last_benchmark_results:
            QMessageBox.warning(
                self,
                "Dataset Not Benchmarked",
                "The selected dataset was not included in the last "
                "completed benchmark."
            )
            return

        algorithm_codes = {
            "Merge Sort": "merge",
            "Quick Sort": "quick",
            "Heap Sort": "heap",
            "std::sort": "std"
        }

        algorithm_code = algorithm_codes[algorithm_name]

        trace_folder = (
            Path(tempfile.gettempdir())
            / "SpeedBench"
            / "visualizations"
        )

        trace_folder.mkdir(parents=True, exist_ok=True)

        trace_path = trace_folder / (
            f"{algorithm_code}_{dataset_size}.txt"
        )

        self.visualization_trace_path = trace_path

        # Remember the exact benchmark associated with this trace.
        self.pending_visualization_algorithm = algorithm_name
        self.pending_visualization_dataset = dataset_size

        self.generate_visualization_button.setEnabled(False)
        self.generate_visualization_button.setText(
            "Generating Visualization..."
        )

        self.visualization_status_label.setText(
            f"Generating {algorithm_name} trace for "
            f"{dataset_size:,} numbers..."
        )

        try:

            self.benchmark_runner.generate_visualization_trace(
                algorithm=algorithm_code,
                dataset_size=dataset_size,
                output_path=trace_path,
                input_pattern=self.last_benchmark_input_pattern,
            )

        except Exception as error:

            self.generate_visualization_button.setEnabled(True)
            self.generate_visualization_button.setText(
                "Generate & Open Visualization"
            )

            self.visualization_status_label.setText(
                "Could not start visualization generation."
            )

            QMessageBox.critical(
                self,
                "Visualization Error",
                str(error)
            )

    def handle_visualization_finished(self, success, message):

        self.generate_visualization_button.setEnabled(
            bool(self.last_benchmark_results)
        )

        self.generate_visualization_button.setText(
            "Generate & Open Visualization"
        )

        if not success:

            self.visualization_status_label.setText(
                "Visualization generation failed."
            )

            QMessageBox.critical(
                self,
                "Visualization Failed",
                message or "The C++ visualization process failed."
            )

            return

        trace_path = self.visualization_trace_path

        if trace_path is None or not trace_path.exists():

            self.visualization_status_label.setText(
                "The engine finished, but the trace file was not found."
            )

            QMessageBox.critical(
                self,
                "Trace File Missing",
                "The visualization engine did not produce the expected "
                "trace file."
            )

            return

        # Retrieve the benchmark selection associated with this trace.
        dataset_size = self.pending_visualization_dataset
        algorithm_name = self.pending_visualization_algorithm

        # Make sure the corresponding benchmark results still exist.
        if (
            not self.last_benchmark_results
            or dataset_size not in self.last_benchmark_results
            or algorithm_name not in self.last_benchmark_results[dataset_size]
        ):

            self.visualization_status_label.setText(
                "Benchmark results could not be matched to this visualization."
            )

            QMessageBox.warning(
                self,
                "Benchmark Data Missing",
                "The visualization trace exists, but the corresponding "
                "benchmark results could not be found."
            )

            return

        try:

            # Load the C++ visualization trace first.
            self.sorting_visualizer.load_trace_file(
                str(trace_path)
            )

            # Retrieve all four actual median measurements for this dataset.
            dataset_results = self.last_benchmark_results[dataset_size]

            # Send the real benchmark data to the visualizer.
            self.sorting_visualizer.set_benchmark_context(
                dataset_size=dataset_size,
                algorithm_name=algorithm_name,
                results=dataset_results,
                input_pattern=self.last_benchmark_input_pattern,
            )

        except Exception as error:

            self.visualization_status_label.setText(
                "The trace was generated, but could not be loaded."
            )

            QMessageBox.critical(
                self,
                "Trace Loading Error",
                str(error)
            )

            return

        self.visualization_status_label.setText(
            "Visualization loaded successfully with actual benchmark results."
        )

        self.change_page(6)

    def visualization_process_error(self, error):
        if (
            error
            == self.benchmark_runner.visualization_process.ProcessError.FailedToStart
        ):
            self.handle_visualization_finished(
                False,
                self.benchmark_runner.visualization_process.errorString(),
            )

    # =================================================
    # LIVE OUTPUT
    # =================================================

    def handle_live_output(self, text):

        self.benchmark_console.moveCursor(
            self.benchmark_console.textCursor().MoveOperation.End
        )

        self.benchmark_console.insertPlainText(text)

        scrollbar = self.benchmark_console.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

        combined = self.benchmark_runner.output

        dataset_match = re.findall(
            r"DATASET SIZE:\s*(\d+)\s+NUMBERS",
            combined
        )

        if dataset_match:

            self.current_dataset = int(dataset_match[-1])

        algorithm_match = re.findall(
            r"Running (Merge Sort|Quick Sort|Heap Sort|std::sort|Shell Sort|Radix Sort|TimSort)\.\.\.",
            combined
        )

        if algorithm_match:

            latest_algorithm = algorithm_match[-1]

            if latest_algorithm != self.current_algorithm:

                self.current_algorithm = latest_algorithm
                self.completed_stages += 1

            dataset_label = (
                f"{self.current_dataset:,}"
                if self.current_dataset
                else "Preparing dataset"
            )

            self.benchmark_stage.setText(
                f"Running {latest_algorithm} — {dataset_label} numbers"
            )

            if self.total_stages:

                progress = int(
                    self.completed_stages / self.total_stages * 100
                )

                self.progress_bar.setValue(
                    min(progress, 99)
                )

    # =================================================
    # BENCHMARK COMPLETION
    # =================================================

    def check_benchmark_regressions(self, results, completed_run_id):

        enabled = get_bool_setting(
            self.settings_store,
            "alerts/regression_enabled",
            True
        )
        if not enabled:
            return

        threshold = int(
            self.settings_store.value("alerts/regression_percent", 10)
        ) / 100.0

        history = self.database.get_all_history()
        execution_mode = self.get_execution_mode(
            self.current_thread_count
        )
        regressions = []

        for dataset_size, algorithms in results.items():
            for algorithm, current_time in algorithms.items():
                column = self.get_algorithm_column(algorithm)
                prior_times = []

                for row in history:
                    if (
                        row["run_id"] != completed_run_id
                        and row["cpu_name"] == self.system_info["cpu_name"]
                        and row["dataset_size"] == dataset_size
                        and row["execution_mode"] == execution_mode
                        and row.get(column) is not None
                    ):
                        prior_times.append(float(row[column]))

                if len(prior_times) < 2:
                    continue

                baseline = statistics.median(prior_times[-5:])
                if baseline <= 0:
                    continue

                increase = (current_time - baseline) / baseline
                if increase >= threshold:
                    regressions.append(
                        f"{algorithm} / {dataset_size:,}: "
                        f"{increase * 100:.1f}% slower "
                        f"({current_time:.3f} ms vs {baseline:.3f} ms)"
                    )

        if regressions:
            QMessageBox.warning(
                self,
                "Benchmark Regression Detected",
                "The following results are slower than their recent baseline:\n\n"
                + "\n".join(regressions[:8])
            )

    def benchmark_process_error(self, error):

        if error == self.benchmark_runner.process.ProcessError.FailedToStart:
            self.benchmark_hang_timer.stop()
            self.reset_benchmark_controls()
            self.benchmark_status.setText("Failed")
            self.benchmark_stage.setText(
                "Could not start the benchmark engine."
            )
            QMessageBox.critical(
                self,
                "Benchmark Engine Error",
                self.benchmark_runner.process.errorString(),
            )
            return

        if error == self.benchmark_runner.process.ProcessError.Crashed:
            self.benchmark_hang_timer.stop()
            QMessageBox.critical(
                self,
                "Benchmark Engine Crashed",
                "The benchmark engine crashed. No partial results "
                "were saved."
            )

    def benchmark_process_hang(self):

        if not self.benchmark_runner.is_running():
            return

        self.benchmark_runner.process.kill()
        self.reset_benchmark_controls()
        self.benchmark_status.setText("Failed")
        self.benchmark_stage.setText(
            "The benchmark engine exceeded the 10-minute timeout."
        )
        QMessageBox.critical(
            self,
            "Benchmark Hang Detected",
            "The benchmark engine stopped responding and was terminated "
            "after 10 minutes. No partial results were saved."
        )

    def benchmark_finished(self, exit_code, exit_status):

        self.benchmark_hang_timer.stop()

        self.benchmark_runner.read_output()
        self.benchmark_runner.read_error()

        self.reset_benchmark_controls()
        if self.benchmark_cancel_requested:
            self.benchmark_cancel_requested = False
            self.benchmark_status.setText("Cancelled")
            self.benchmark_stage.setText(
                "The benchmark was stopped. No partial results were saved."
            )
            QMessageBox.information(
                self,
                "Benchmark Cancelled",
                "The running benchmark was stopped.",
            )
            return

        output = self.benchmark_runner.output

        if (
            exit_status
            == self.benchmark_runner.process.ExitStatus.CrashExit
        ):
            self.benchmark_status.setText("Failed")
            self.benchmark_stage.setText(
                "The benchmark engine crashed."
            )
            QMessageBox.critical(
                self,
                "Benchmark Engine Crashed",
                "The benchmark engine crashed and no partial results "
                "were saved."
            )
            return

        if exit_code != 0:

            self.benchmark_status.setText("Failed")
            self.benchmark_stage.setText(
                "The benchmark engine encountered an error."
            )

            QMessageBox.critical(
                self,
                "Benchmark Failed",
                output or "The benchmark engine exited unexpectedly."
            )

            return

        results = self.parse_benchmark_output(output)

        # Validate selected datasets
        for dataset_size in self.current_datasets:

            if dataset_size not in results:

                self.benchmark_status.setText("Failed")

                QMessageBox.warning(
                    self,
                    "Results Error",
                    f"Missing results for {dataset_size:,} numbers."
                )

                return

            for algorithm in self.algorithms:

                if algorithm not in results[dataset_size]:

                    self.benchmark_status.setText("Failed")

                    QMessageBox.warning(
                        self,
                        "Results Error",
                        f"Missing {algorithm} results for "
                        f"{dataset_size:,} numbers."
                    )

                    return

        try:

            completed_run_id = self.database.save_benchmark_run(
                cpu_name=self.system_info["cpu_name"],
                results=results,
                warmup_runs=1,
                repetitions=5,
                execution_mode=self.get_execution_mode(
                    self.current_thread_count
                ),
                physical_cores=int(
                    self.system_info.get("physical_cores") or 0
                ),
                total_ram_gb=float(
                    self.system_info.get("total_ram") or 0
                ),
                os_name=str(self.system_info.get("os_name") or ""),
                input_pattern=self.current_input_pattern,
            )

        except Exception as error:

            self.benchmark_status.setText("Failed")

            QMessageBox.critical(
                self,
                "Database Error",
                f"The benchmark completed, but saving failed:\n\n{error}"
            )

            return

        self.check_benchmark_regressions(
            results,
            completed_run_id
        )

        # Keep the completed results available for online submission
        self.last_benchmark_results = results
        self.last_benchmark_thread_count = self.current_thread_count

        # Enable visualization only for datasets completed in this run.
        self.visualization_dataset_selector.clear()

        for dataset_size in self.current_datasets:

            if dataset_size == 100000:
                label = "100K"

            elif dataset_size == 1000000:
                label = "1M"

            else:
                label = "10M"

            self.visualization_dataset_selector.addItem(
                label,
                dataset_size
            )

        self.visualization_dataset_selector.setEnabled(True)

        self.generate_visualization_button.setEnabled(True)

        self.visualization_status_label.setText(
            "Choose an algorithm and dataset, then generate its trace."
        )

        self.upload_results_button.setEnabled(True)

        self.upload_results_button.setText(
            "Upload Results to Online Leaderboard"
        )
        self.upload_results_button.setToolTip(
            "Upload the completed benchmark with its selected thread count."
        )

        # Update status
        self.benchmark_status.setText("Completed")

        self.benchmark_stage.setText(
            "All selected benchmarks completed successfully."
        )

        self.progress_bar.setValue(100)
        self.refresh_overall_category_scores()

        # Update Dashboard
        self.test_count = self.database.get_result_count()

        self.tests_completed_label.setText(
            str(self.test_count)
        )

        self.latest_merge_time = (
            self.database.get_latest_merge_result(
                self.system_info["cpu_name"]
            )
        )

        self.best_merge_time = (
            self.database.get_best_merge_result(
                self.system_info["cpu_name"]
            )
        )

        self.latest_merge_label.setText(
            self.format_time(self.latest_merge_time)
        )

        self.best_merge_label.setText(
            self.format_time(self.best_merge_time)
        )

        # Update 1M Dashboard results if included
        if 1000000 in results:

            million_results = results[1000000]
            self.dashboard_results_heading.setText(
                "LATEST BENCHMARK RESULTS — 1 MILLION NUMBERS — "
                f"{self.get_execution_mode(self.current_thread_count)}"
            )

            for algorithm in self.algorithms:

                self.algorithm_labels[algorithm].setText(
                    f"{algorithm}: {million_results[algorithm]:.4f} ms"
                )

        # Populate Benchmark page results
        self.populate_benchmark_results(results)

        # Refresh other pages
        self.leaderboard_thread_filter.setValue(
            self.current_thread_count
        )
        self.refresh_history()
        self.refresh_leaderboard()
        self.refresh_performance_chart()

        QMessageBox.information(
            self,
            "Benchmark Complete",
            f"{len(self.current_datasets) * len(self.algorithms)} measurements "
            "were saved successfully!\n\n"
            "You can now upload these results to the online leaderboard."
        )

    def stop_running_benchmark(self):
        if not self.benchmark_runner.is_running():
            return
        self.benchmark_cancel_requested = True
        self.stop_benchmark_button.setEnabled(False)
        self.benchmark_status.setText("Cancelling")
        self.benchmark_stage.setText(
            "Stopping the benchmark engine..."
        )
        self.benchmark_runner.process.kill()

    def reset_benchmark_controls(self):

        self.stop_benchmark_button.setEnabled(False)
        self.benchmark_page_button.setEnabled(True)

        self.benchmark_page_button.setText(
            "Start Selected Benchmark"
        )

        self.run_button.setEnabled(True)
        self.run_button.setText("Run CPU Benchmark")
        self.thread_count_selector.setEnabled(True)
        self.input_pattern_selector.setEnabled(True)

    def populate_benchmark_results(self, results):

        rows = []

        for dataset_size, algorithms in results.items():

            for algorithm, time_ms in algorithms.items():

                rows.append((
                    dataset_size,
                    algorithm,
                    time_ms
                ))

        self.benchmark_results_table.setRowCount(len(rows))

        for row, (dataset_size, algorithm, time_ms) in enumerate(rows):

            if dataset_size >= 1000000:
                dataset_label = f"{dataset_size // 1000000}M"

            else:
                dataset_label = f"{dataset_size // 1000}K"

            values = [
                dataset_label,
                algorithm,
                f"{time_ms:.4f} ms"
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(str(value))

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                self.benchmark_results_table.setItem(
                    row,
                    column,
                    item
                )

    # =================================================
    # ONLINE SUBMISSION
    # =================================================

    def export_html_benchmark_report(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Benchmark Report",
            "speedbench-report.html",
            "HTML report (*.html)",
        )
        if not file_path:
            return
        try:
            snapshot = self.get_current_benchmark_snapshot()
            scores = get_overall_category_scores(
                self.database.get_all_history(),
                self.database.get_device_benchmarks(),
                self.last_benchmark_results,
            )
            write_html_benchmark_report(
                file_path,
                self.system_info,
                snapshot,
                sensor_summary=self.get_stress_sensor_summary(),
                environment=get_power_environment(),
                category_scores=scores,
            )
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.critical(
                self,
                "Report Export Failed",
                f"Could not export the benchmark report: {error}",
            )
            return
        QMessageBox.information(
            self,
            "Report Exported",
            f"Benchmark report exported to:\n{file_path}",
        )

    def upload_benchmark_results(self):

        if not self.system_info_ready:
            QMessageBox.warning(
                self,
                "System Information Loading",
                "Wait for system detection to finish before uploading "
                "benchmark results.",
            )
            return

        if not self.last_benchmark_results:

            QMessageBox.warning(
                self,
                "No Benchmark Results",
                "Run a benchmark before uploading results."
            )

            return

        if self.last_submission_id is not None:

            QMessageBox.information(
                self,
                "Already Uploaded",
                f"This benchmark was already uploaded.\n\n"
                f"Submission ID: {self.last_submission_id}"
            )

            return

        self.upload_results_button.setEnabled(False)

        self.upload_results_button.setText("Uploading Results...")

        QApplication.processEvents()

        try:

            response = self.api.submit_benchmark(
                hardware=self.system_info,
                results=self.last_benchmark_results,
                benchmark_version=self.BENCHMARK_VERSION,
                execution_mode=self.get_execution_mode(
                    self.last_benchmark_thread_count
                ),
                input_pattern=self.last_benchmark_input_pattern,
            )

            self.last_submission_id = response["submission_id"]

            self.upload_results_button.setText(
                f"Uploaded — Submission #{self.last_submission_id}"
            )

            QMessageBox.information(
                self,
                "Upload Successful",
                "Your benchmark results were uploaded successfully!\n\n"
                f"Submission ID: {self.last_submission_id}\n"
                f"Benchmark version: {self.BENCHMARK_VERSION}"
            )

            self.refresh_leaderboard()

        except Exception as error:

            self.upload_results_button.setEnabled(True)

            self.upload_results_button.setText(
                "Upload Results to Online Leaderboard"
            )
            self.upload_results_button.setToolTip(
                "Upload the completed benchmark with its selected thread count."
            )

            QMessageBox.critical(
                self,
                "Upload Failed",
                str(error)
            )

    # =================================================
    # PARSE ENGINE OUTPUT
    # =================================================

    def parse_benchmark_output(self, output):

        results = {}

        sections = re.finditer(
            r"DATASET SIZE:\s*(\d+)\s+NUMBERS(.*?)(?=DATASET SIZE:|ALL BENCHMARKS COMPLETE|BENCHMARK VERIFICATION FAILED|\Z)",
            output,
            re.DOTALL
        )

        for section in sections:

            dataset_size = int(section.group(1))
            section_text = section.group(2)

            algorithm_results = {}

            for algorithm in self.algorithms:

                escaped_name = re.escape(algorithm)

                match = re.search(
                    escaped_name
                    + r"\s+median:\s*([\d.]+)\s*ms",
                    section_text
                )

                if match:

                    algorithm_results[algorithm] = float(
                        match.group(1)
                    )

            if algorithm_results:
                results[dataset_size] = algorithm_results

        return results

    # =================================================
    # PERFORMANCE CHART
    # =================================================

    def refresh_performance_chart(self):

        if not hasattr(self, "performance_canvas"):
            return

        algorithm = self.chart_algorithm_filter.currentText()
        dataset_size = self.chart_dataset_filter.currentData()
        execution_mode = self.chart_thread_filter.currentData()
        input_pattern = str(self.chart_pattern_filter.currentData())

        history = self.database.get_all_history()

        filtered_results = []

        for result in history:

            if result["cpu_name"] != self.system_info["cpu_name"]:
                continue

            if result["dataset_size"] != dataset_size:
                continue

            if result["input_pattern"] != input_pattern:
                continue

            if (
                execution_mode != "All modes"
                and result["execution_mode"] != execution_mode
            ):
                continue

            time_value = result.get(
                self.get_algorithm_column(algorithm)
            )

            if time_value is None:
                continue

            filtered_results.append({
                "run_id": result["run_id"],
                "date": result["benchmark_date"],
                "time": time_value
            })

        filtered_results.sort(
            key=lambda result: result["run_id"]
        )

        self.performance_figure.clear()

        axes = self.performance_figure.add_subplot(111)
        palette = getattr(
            self,
            "current_palette",
            self.THEMES.get(
                getattr(self, "current_theme", "Dark"),
                self.THEMES["Dark"]
            )
        )
        chart_background = palette["chart"]
        chart_text = palette["muted"]
        chart_grid = palette["grid"]
        chart_title = palette["title"]

        self.performance_figure.patch.set_facecolor(chart_background)
        axes.set_facecolor(chart_background)

        axes.tick_params(
            colors=chart_text,
            labelsize=9
        )

        axes.xaxis.label.set_color(chart_text)
        axes.yaxis.label.set_color(chart_text)
        axes.title.set_color(chart_title)

        for spine in axes.spines.values():
            spine.set_color(chart_grid)

        axes.grid(
            True,
            color=chart_grid,
            linestyle="--",
            linewidth=0.6,
            alpha=0.7
        )

        if not filtered_results:

            axes.text(
                0.5,
                0.5,
                "No benchmark history available",
                color=chart_text,
                fontsize=13,
                ha="center",
                va="center",
                transform=axes.transAxes
            )

            axes.set_xticks([])
            axes.set_yticks([])

            self.chart_status.setText(
                "Run a benchmark to begin tracking your performance."
            )

        else:

            times = [
                result["time"]
                for result in filtered_results
            ]

            session_numbers = list(
                range(1, len(times) + 1)
            )

            axes.plot(
                session_numbers,
                times,
                marker="o",
                markersize=7,
                linewidth=2,
                color="#4D79FF"
            )

            axes.set_title(
                f"{algorithm} — {dataset_size:,} numbers",
                fontsize=12,
                pad=15
            )

            axes.set_xlabel("Benchmark Session")
            axes.set_ylabel("Execution Time (ms)")

            tick_step = max(
                1,
                math.ceil(len(filtered_results) / 8)
            )

            tick_positions = list(
                range(1, len(times) + 1, tick_step)
            )

            if tick_positions[-1] != len(times):
                tick_positions.append(len(times))

            tick_labels = []

            for position in tick_positions:

                date_text = filtered_results[position - 1]["date"]

                try:

                    date_value = datetime.fromisoformat(
                        date_text
                    )

                    tick_labels.append(
                        date_value.strftime("%m/%d %H:%M")
                    )

                except ValueError:

                    tick_labels.append(str(position))

            axes.set_xticks(
                tick_positions,
                tick_labels
            )

            axes.tick_params(
                axis="x",
                labelrotation=25
            )

            axes.set_xlim(0.5, len(times) + 0.5)

            self.chart_status.setText(
                f"{len(filtered_results)} benchmark session(s) displayed. "
                f"Latest {input_pattern} input result: {times[-1]:.4f} ms."
            )

        self.performance_figure.tight_layout()
        self.performance_canvas.draw()

    @staticmethod
    def get_algorithm_column(algorithm):

        columns = {
            "Merge Sort": "merge_sort_ms",
            "Quick Sort": "quick_sort_ms",
            "Heap Sort": "heap_sort_ms",
            "std::sort": "std_sort_ms",
            "Shell Sort": "shell_sort_ms",
            "Radix Sort": "radix_sort_ms",
            "TimSort": "timsort_ms"
        }

        return columns[algorithm]

    # =================================================
    # LEADERBOARDS
    # =================================================

    def create_leaderboards_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)

        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("CPU Leaderboards")
        title.setObjectName("PageTitle")

        subtitle = QLabel(
            "Compare processor performance locally or with other users online."
        )
        subtitle.setObjectName("Muted")

        layout.addWidget(title)
        layout.addWidget(subtitle)

        filters_layout = QHBoxLayout()

        self.algorithm_filter = QComboBox()
        self.algorithm_filter.addItems(self.algorithms)

        self.dataset_filter = QComboBox()
        self.dataset_filter.addItem("100,000 numbers (100K)", 100000)
        self.dataset_filter.addItem("1,000,000 numbers (1M)", 1000000)
        self.dataset_filter.addItem("10,000,000 numbers (10M)", 10000000)

        self.leaderboard_thread_filter = QSpinBox()
        self.leaderboard_thread_filter.setRange(1, 512)
        self.leaderboard_thread_filter.setValue(1)
        self.leaderboard_thread_filter.setSuffix(" threads")

        self.leaderboard_source_filter = QComboBox()
        self.leaderboard_source_filter.addItems([
            "Local",
            "Online"
        ])

        filters_layout.addWidget(QLabel("Source:"))
        filters_layout.addWidget(self.leaderboard_source_filter)
        filters_layout.addSpacing(15)

        filters_layout.addWidget(QLabel("Algorithm:"))
        filters_layout.addWidget(self.algorithm_filter)
        filters_layout.addSpacing(20)

        filters_layout.addWidget(QLabel("Dataset:"))
        filters_layout.addWidget(self.dataset_filter)
        filters_layout.addSpacing(15)

        self.leaderboard_pattern_filter = QComboBox()
        for pattern, label in BENCHMARK_INPUT_PATTERNS:
            self.leaderboard_pattern_filter.addItem(label, pattern)
        filters_layout.addWidget(QLabel("Input:"))
        filters_layout.addWidget(self.leaderboard_pattern_filter)
        filters_layout.addSpacing(15)

        filters_layout.addWidget(QLabel("Benchmark threads:"))
        filters_layout.addWidget(self.leaderboard_thread_filter)
        filters_layout.addStretch()

        layout.addLayout(filters_layout)

        hardware_filters = QHBoxLayout()
        self.leaderboard_cpu_filter = QLineEdit()
        self.leaderboard_cpu_filter.setPlaceholderText(
            "Filter CPU name"
        )
        self.leaderboard_cpu_filter.setMaximumWidth(240)

        self.leaderboard_core_filter = QSpinBox()
        self.leaderboard_core_filter.setRange(0, 256)
        self.leaderboard_core_filter.setSpecialValueText("Any cores")
        self.leaderboard_core_filter.setValue(0)

        self.leaderboard_ram_filter = QDoubleSpinBox()
        self.leaderboard_ram_filter.setRange(0, 4096)
        self.leaderboard_ram_filter.setDecimals(0)
        self.leaderboard_ram_filter.setSingleStep(4)
        self.leaderboard_ram_filter.setSuffix(" GB min")
        self.leaderboard_ram_filter.setSpecialValueText("Any RAM")
        self.leaderboard_ram_filter.setValue(0)

        hardware_filters.addWidget(QLabel("CPU:"))
        hardware_filters.addWidget(self.leaderboard_cpu_filter)
        hardware_filters.addWidget(QLabel("Physical cores:"))
        hardware_filters.addWidget(self.leaderboard_core_filter)
        hardware_filters.addWidget(QLabel("Memory:"))
        hardware_filters.addWidget(self.leaderboard_ram_filter)
        hardware_filters.addStretch()
        layout.addLayout(hardware_filters)

        local_results_layout = QHBoxLayout()
        self.export_local_results_button = QPushButton(
            "Export Local Results"
        )
        self.export_local_results_button.clicked.connect(
            self.export_local_results
        )

        self.import_local_results_button = QPushButton(
            "Import Results"
        )
        self.import_local_results_button.clicked.connect(
            self.import_local_results
        )

        local_results_layout.addWidget(
            self.export_local_results_button
        )
        local_results_layout.addWidget(
            self.import_local_results_button
        )
        local_results_layout.addStretch()
        layout.addLayout(local_results_layout)

        description = QLabel(
            "Rankings are calculated using the median of recorded benchmark "
            "sessions. Export or import your complete local history as a "
            "SpeedBench JSON file. Scores show throughput points "
            "(1,000 input elements sorted per second)."
        )
        description.setObjectName("Muted")
        layout.addWidget(description)

        self.online_warning_label = QLabel(
            "Development server: online rankings may contain test submissions."
        )
        self.online_warning_label.setObjectName("Muted")
        self.online_warning_label.setWordWrap(True)
        self.online_warning_label.hide()

        layout.addWidget(self.online_warning_label)

        self.leaderboard_table = QTableWidget()
        self.leaderboard_table.setColumnCount(5)

        self.leaderboard_table.setHorizontalHeaderLabels([
            "Rank",
            "Processor",
            "Median Time",
            "Sessions",
            "Score (pts)",
        ])

        self.leaderboard_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.leaderboard_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.leaderboard_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.leaderboard_table.setAlternatingRowColors(True)

        layout.addWidget(self.leaderboard_table)

        self.leaderboard_status = QLabel("")
        self.leaderboard_status.setObjectName("Muted")
        layout.addWidget(self.leaderboard_status)

        layout.addStretch()

        self.algorithm_filter.currentIndexChanged.connect(
            self.refresh_leaderboard
        )

        self.dataset_filter.currentIndexChanged.connect(
            self.refresh_leaderboard
        )

        self.leaderboard_pattern_filter.currentIndexChanged.connect(
            self.refresh_leaderboard
        )

        self.leaderboard_thread_filter.valueChanged.connect(
            self.refresh_leaderboard
        )

        self.leaderboard_source_filter.currentIndexChanged.connect(
            self.refresh_leaderboard
        )
        self.leaderboard_cpu_filter.editingFinished.connect(
            self.refresh_leaderboard
        )
        self.leaderboard_core_filter.valueChanged.connect(
            self.refresh_leaderboard
        )
        self.leaderboard_ram_filter.valueChanged.connect(
            self.refresh_leaderboard
        )

        self.refresh_leaderboard()

        return page

    def refresh_leaderboard(self):

        algorithm = self.algorithm_filter.currentText()
        dataset_size = self.dataset_filter.currentData()
        input_pattern = str(
            self.leaderboard_pattern_filter.currentData()
        )
        execution_mode = self.get_execution_mode(
            self.leaderboard_thread_filter.value()
        )
        source = self.leaderboard_source_filter.currentText()
        cpu_query = self.leaderboard_cpu_filter.text().strip()
        minimum_cores = self.leaderboard_core_filter.value()
        minimum_ram_gb = self.leaderboard_ram_filter.value()

        local_source_selected = source == "Local"
        self.export_local_results_button.setEnabled(
            local_source_selected
        )
        self.import_local_results_button.setEnabled(
            local_source_selected
        )

        self.leaderboard_table.setRowCount(0)

        # Local leaderboard
        if source == "Local":

            self.online_warning_label.hide()

            results = self.database.get_leaderboard(
                algorithm,
                dataset_size,
                execution_mode,
                input_pattern=input_pattern,
                cpu_query=cpu_query,
                minimum_cores=minimum_cores,
                minimum_ram_gb=minimum_ram_gb
            )

            self.leaderboard_table.setRowCount(len(results))

            for row, result in enumerate(results):

                values = [
                    str(result["rank"]),
                    result["cpu_name"],
                    f'{result["median_time"]:.4f} ms',
                    str(result["test_count"]),
                    f'{sorting_score_points(dataset_size, result["median_time"]):,.0f}'
                ]

                for column, value in enumerate(values):

                    item = QTableWidgetItem(str(value))

                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                    self.leaderboard_table.setItem(
                        row,
                        column,
                        item
                    )

            if results:

                self.leaderboard_status.setText(
                    f"{len(results)} processor model(s) found in local "
                    f"history for {execution_mode} and {input_pattern} input."
                )

            else:

                self.leaderboard_status.setText(
                    "No local benchmark results are available for this "
                    f"{execution_mode} and {input_pattern} input selection yet."
                )

            return

        # Online leaderboard
        self.online_warning_label.show()

        self.leaderboard_status.setText(
            "Connecting to the SpeedBench server..."
        )

        QApplication.processEvents()

        try:

            response = self.api.get_leaderboard(
                algorithm=algorithm,
                dataset_size=dataset_size,
                benchmark_version=self.BENCHMARK_VERSION,
                input_pattern=input_pattern,
                execution_mode=execution_mode,
                cpu_query=cpu_query,
                minimum_cores=minimum_cores,
                minimum_ram_gb=minimum_ram_gb
            )

            results = response.get("results", [])

            self.leaderboard_table.setRowCount(len(results))

            for row, result in enumerate(results):

                values = [
                    str(result["rank"]),
                    result["cpu_name"],
                    f'{result["median_time_ms"]:.4f} ms',
                    str(result["submission_count"]),
                    f'{sorting_score_points(dataset_size, result["median_time_ms"]):,.0f}'
                ]

                for column, value in enumerate(values):

                    item = QTableWidgetItem(str(value))

                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                    self.leaderboard_table.setItem(
                        row,
                        column,
                        item
                    )

            if results:

                self.leaderboard_status.setText(
                    f"{len(results)} processor model(s) found online. "
                    f"Showing {execution_mode} {input_pattern} input results. "
                    "Lower benchmark times receive higher rankings."
                )

            else:

                self.leaderboard_status.setText(
                    "The online server is connected, but no results "
                    f"are available for this {execution_mode} and "
                    f"{input_pattern} input selection."
                )

        except Exception as error:

            self.leaderboard_status.setText(
                f"Could not retrieve online leaderboard: {error}"
            )

    def export_local_results(self):

        if self.database.get_result_count() == 0:
            QMessageBox.information(
                self,
                "No Local Results",
                "There are no local benchmark results to export."
            )
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Local Benchmark Results",
            "speedbench-results.json",
            "SpeedBench results (*.json)"
        )

        if not file_path:
            return

        try:
            export_data = self.database.export_history()
            Path(file_path).write_text(
                json.dumps(export_data, indent=2),
                encoding="utf-8"
            )
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.critical(
                self,
                "Export Failed",
                f"Could not export local benchmark results: {error}"
            )
            return

        QMessageBox.information(
            self,
            "Export Complete",
            f"Local benchmark results were exported to:\n{file_path}"
        )

    def import_local_results(self):

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Local Benchmark Results",
            "",
            "SpeedBench results (*.json)"
        )

        if not file_path:
            return

        try:
            payload = json.loads(
                Path(file_path).read_text(encoding="utf-8")
            )
            imported_count, skipped_count = (
                self.database.import_history(payload)
            )
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.critical(
                self,
                "Import Failed",
                f"Could not import local benchmark results: {error}"
            )
            return

        self.test_count = self.database.get_result_count()
        self.tests_completed_label.setText(str(self.test_count))
        self.latest_merge_time = self.database.get_latest_merge_result(
            self.system_info["cpu_name"]
        )
        self.best_merge_time = self.database.get_best_merge_result(
            self.system_info["cpu_name"]
        )
        self.latest_merge_label.setText(
            self.format_time(self.latest_merge_time)
        )
        self.best_merge_label.setText(
            self.format_time(self.best_merge_time)
        )
        self.refresh_leaderboard()
        self.refresh_history()
        self.refresh_performance_chart()

        QMessageBox.information(
            self,
            "Import Complete",
            f"Imported {imported_count} benchmark session(s). "
            f"Skipped {skipped_count} duplicate session(s)."
        )

    # =================================================
    # HISTORY
    # =================================================

    def create_history_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)

        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("Benchmark History")
        title.setObjectName("PageTitle")

        subtitle = QLabel(
            "View your previous sorting benchmark measurements."
        )
        subtitle.setObjectName("Muted")

        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(13)

        self.history_table.setHorizontalHeaderLabels([
            "Date",
            "Processor",
            "Dataset",
            "Input Pattern",
            "Execution Mode",
            "Merge Sort",
            "Quick Sort",
            "Heap Sort",
            "std::sort",
            "Shell Sort",
            "Radix Sort",
            "TimSort",
            "Annotation"
        ])

        self.history_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.history_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.history_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.history_table.setAlternatingRowColors(True)
        self.history_table.itemDoubleClicked.connect(
            self.edit_history_annotation
        )

        layout.addWidget(self.history_table)

        self.refresh_history()

        return page

    def edit_history_annotation(self, item):

        row = item.row()
        date_item = self.history_table.item(row, 0)

        if date_item is None:
            return

        run_id = date_item.data(Qt.ItemDataRole.UserRole)

        if run_id is None:
            return

        current = self.database.get_annotation(run_id)
        note, accepted = QInputDialog.getMultiLineText(
            self,
            "Benchmark Annotation",
            "Add notes about cooling, BIOS settings, overclocking, "
            "drivers, or test conditions:",
            current
        )

        if not accepted:
            return

        self.database.set_annotation(run_id, note)
        self.refresh_history()

    def refresh_history(self):

        results = self.database.get_all_history()

        self.history_table.setRowCount(len(results))

        for row, result in enumerate(results):

            dataset_size = result["dataset_size"]

            if dataset_size >= 1000000:
                dataset_label = f"{dataset_size // 1000000}M"

            else:
                dataset_label = f"{dataset_size // 1000}K"

            values = [
                result["benchmark_date"].replace("T", " "),
                result["cpu_name"],
                dataset_label,
                dict(BENCHMARK_INPUT_PATTERNS).get(
                    result["input_pattern"],
                    result["input_pattern"],
                ),
                result["execution_mode"],
                self.format_time(result["merge_sort_ms"]),
                self.format_time(result["quick_sort_ms"]),
                self.format_time(result["heap_sort_ms"]),
                self.format_time(result["std_sort_ms"]),
                self.format_time(result["shell_sort_ms"]),
                self.format_time(result["radix_sort_ms"]),
                self.format_time(result["timsort_ms"]),
                result["annotation"] or "Double-click to add"
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        result["run_id"]
                    )

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                self.history_table.setItem(
                    row,
                    column,
                    item
                )

    # =================================================
    # BENCHMARK PROFILES
    # =================================================

    def get_current_benchmark_snapshot(self):
        hardware = {
            "cpu_name": self.system_info["cpu_name"],
            "physical_cores": self.system_info["physical_cores"],
            "logical_threads": self.system_info["logical_threads"],
            "total_ram_gb": (
                float(self.system_info["total_ram"]) / (1024 ** 3)
                if self.system_info["total_ram"] else 0
            ),
            "os_name": self.system_info["os_name"],
            "os_version": self.system_info["os_version"],
            "architecture": self.system_info["architecture"],
        }
        settings = {
            "theme": self.current_theme,
            "thread_count": int(self.current_thread_count),
            "input_pattern": str(self.current_input_pattern),
        }
        results = {}

        if self.last_benchmark_results:
            for dataset_size, algorithms in self.last_benchmark_results.items():
                dataset_label = (
                    f"{int(dataset_size) // 1000000}M"
                    if int(dataset_size) >= 1000000
                    else f"{int(dataset_size) // 1000}K"
                )
                for algorithm, time_ms in algorithms.items():
                    results[f"{algorithm} ({dataset_label})"] = float(time_ms)
        else:
            history = self.database.get_all_history()
            if history:
                latest = history[0]
                dataset_label = (
                    f"{latest['dataset_size'] // 1000000}M"
                    if latest["dataset_size"] >= 1000000
                    else f"{latest['dataset_size'] // 1000}K"
                )
                for algorithm in self.algorithms:
                    column = self.get_algorithm_column(algorithm)
                    value = latest.get(column)
                    if value is not None:
                        results[f"{algorithm} ({dataset_label})"] = float(value)

        for benchmark in self.database.get_device_benchmarks():
            device_name = benchmark["device_name"]
            metric_name = benchmark["metric_one_name"]
            key = f'{benchmark["device_type"]}: {device_name} - {metric_name}'
            results[key] = float(benchmark["metric_one_value"])
            if benchmark["metric_two_name"] and benchmark["metric_two_value"] is not None:
                results[
                    f'{benchmark["device_type"]}: {device_name} - '
                    f'{benchmark["metric_two_name"]}'
                ] = float(benchmark["metric_two_value"])

        return {
            "hardware": hardware,
            "settings": settings,
            "results": results,
        }

    def create_profiles_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(20)

        title = QLabel("Benchmark Profiles")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "Save complete benchmark snapshots and compare future results "
            "with a named baseline."
        )
        subtitle.setObjectName("Muted")
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        actions = QHBoxLayout()
        self.save_profile_button = QPushButton("Save Current Profile")
        self.load_profile_button = QPushButton("Load Settings")
        self.rename_profile_button = QPushButton("Rename")
        self.delete_profile_button = QPushButton("Delete")
        self.save_profile_button.clicked.connect(self.save_benchmark_profile)
        self.load_profile_button.clicked.connect(self.load_benchmark_profile)
        self.rename_profile_button.clicked.connect(self.rename_benchmark_profile)
        self.delete_profile_button.clicked.connect(self.delete_benchmark_profile)
        actions.addWidget(self.save_profile_button)
        actions.addWidget(self.load_profile_button)
        actions.addWidget(self.rename_profile_button)
        actions.addWidget(self.delete_profile_button)
        actions.addStretch()
        layout.addLayout(actions)

        profile_controls = QHBoxLayout()
        profile_controls.addWidget(QLabel("Profile:"))
        self.profile_selector = QComboBox()
        self.profile_selector.setMinimumWidth(260)
        self.profile_selector.currentIndexChanged.connect(
            self.refresh_profile_comparison
        )
        profile_controls.addWidget(self.profile_selector, 1)
        profile_controls.addWidget(QLabel("Change threshold:"))
        self.profile_threshold = QSpinBox()
        self.profile_threshold.setRange(1, 50)
        self.profile_threshold.setValue(5)
        self.profile_threshold.setSuffix("%")
        self.profile_threshold.valueChanged.connect(
            self.refresh_profile_comparison
        )
        profile_controls.addWidget(self.profile_threshold)
        layout.addLayout(profile_controls)

        self.profile_hardware_label = QLabel("")
        self.profile_hardware_label.setObjectName("Muted")
        self.profile_hardware_label.setWordWrap(True)
        layout.addWidget(self.profile_hardware_label)

        self.profile_table = QTableWidget()
        self.profile_table.setColumnCount(5)
        self.profile_table.setHorizontalHeaderLabels([
            "Metric", "Baseline", "Current", "Change", "Status"
        ])
        self.profile_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.profile_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.profile_table.setAlternatingRowColors(True)
        layout.addWidget(self.profile_table)

        self.profile_status_label = QLabel("")
        self.profile_status_label.setObjectName("Muted")
        self.profile_status_label.setWordWrap(True)
        layout.addWidget(self.profile_status_label)
        layout.addStretch()

        self.refresh_profiles()
        return page

    def refresh_profiles(self):
        if not hasattr(self, "profile_selector"):
            return
        selected_id = self.profile_selector.currentData()
        self.profile_selector.blockSignals(True)
        self.profile_selector.clear()
        profiles = self.database.get_benchmark_profiles()
        for profile in profiles:
            date = profile["profile_date"].replace("T", " ")
            self.profile_selector.addItem(
                f'{profile["name"]} ({date})',
                profile["id"],
            )
        self.profile_selector.blockSignals(False)
        if selected_id is not None:
            index = self.profile_selector.findData(selected_id)
            if index >= 0:
                self.profile_selector.setCurrentIndex(index)
        self.refresh_profile_comparison()

    def get_selected_profile(self):
        profile_id = self.profile_selector.currentData()
        if profile_id is None:
            return None
        for profile in self.database.get_benchmark_profiles():
            if profile["id"] == profile_id:
                return profile
        return None

    def save_benchmark_profile(self):
        name, accepted = QInputDialog.getText(
            self,
            "Save Benchmark Profile",
            "Profile name:",
        )
        if not accepted:
            return
        try:
            snapshot = self.get_current_benchmark_snapshot()
            self.database.save_benchmark_profile(
                name,
                snapshot["hardware"],
                snapshot["settings"],
                snapshot["results"],
            )
        except (TypeError, ValueError) as error:
            QMessageBox.warning(
                self,
                "Could Not Save Profile",
                str(error),
            )
            return
        self.refresh_profiles()
        QMessageBox.information(
            self,
            "Profile Saved",
            f'Benchmark profile "{name.strip()}" was saved.',
        )

    def load_benchmark_profile(self):
        profile = self.get_selected_profile()
        if profile is None:
            QMessageBox.information(
                self,
                "No Profile Selected",
                "Create or select a benchmark profile first.",
            )
            return
        settings = profile["settings"]
        if "theme" in settings and settings["theme"] in self.THEMES:
            self.apply_theme(settings["theme"])
        thread_count = int(settings.get("thread_count", 1))
        thread_index = self.thread_count_selector.findData(thread_count)
        if thread_index >= 0:
            self.thread_count_selector.setCurrentIndex(thread_index)
        pattern = str(settings.get("input_pattern", "random"))
        pattern_index = self.input_pattern_selector.findData(pattern)
        if pattern_index >= 0:
            self.input_pattern_selector.setCurrentIndex(pattern_index)
        QMessageBox.information(
            self,
            "Profile Settings Loaded",
            f'Settings from "{profile["name"]}" were applied.',
        )

    def rename_benchmark_profile(self):
        profile = self.get_selected_profile()
        if profile is None:
            return
        name, accepted = QInputDialog.getText(
            self,
            "Rename Benchmark Profile",
            "Profile name:",
            text=profile["name"],
        )
        if not accepted:
            return
        try:
            self.database.rename_benchmark_profile(profile["id"], name)
        except (TypeError, ValueError) as error:
            QMessageBox.warning(self, "Could Not Rename Profile", str(error))
            return
        self.refresh_profiles()

    def delete_benchmark_profile(self):
        profile = self.get_selected_profile()
        if profile is None:
            return
        confirmed = QMessageBox.question(
            self,
            "Delete Benchmark Profile",
            f'Delete "{profile["name"]}"?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirmed != QMessageBox.StandardButton.Yes:
            return
        self.database.delete_benchmark_profile(profile["id"])
        self.refresh_profiles()

    def refresh_profile_comparison(self):
        if not hasattr(self, "profile_table"):
            return
        profile = self.get_selected_profile()
        if profile is None:
            self.profile_hardware_label.setText("No benchmark profiles saved.")
            self.profile_status_label.setText("")
            self.profile_table.setRowCount(0)
            return

        hardware = profile["hardware"]
        ram_gb = hardware.get("total_ram_gb", 0)
        self.profile_hardware_label.setText(
            f'{hardware.get("cpu_name", "Unknown CPU")} | '
            f'{hardware.get("physical_cores", 0)} physical cores | '
            f'{ram_gb:.1f} GB RAM | '
            f'{hardware.get("os_name", "Unknown OS")}'
        )

        current = self.get_current_benchmark_snapshot()["results"]
        lower_is_better = {
            key for key in set(profile["results"]) | set(current)
            if "sort" in key.lower()
            or "duration" in key.lower()
            or "ms)" in key.lower()
            or "latency" in key.lower()
        }
        comparisons = compare_benchmark_profiles(
            profile["results"],
            current,
            threshold_percent=float(self.profile_threshold.value()),
            lower_is_better_keys=lower_is_better,
        )
        self.profile_table.setRowCount(len(comparisons))
        for row, item in enumerate(comparisons):
            baseline = item["baseline"]
            current_value = item["current"]
            if item["change_percent"] is None:
                change = "Missing"
            else:
                change = f'{item["change_percent"]:+.1f}%'
            values = [
                item["name"],
                f"{baseline:.2f}" if baseline is not None else "Missing",
                f"{current_value:.2f}" if current_value is not None else "Missing",
                change,
                item["status"].title(),
            ]
            for column, value in enumerate(values):
                table_item = QTableWidgetItem(str(value))
                table_item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )
                self.profile_table.setItem(row, column, table_item)

        statuses = {}
        for item in comparisons:
            statuses[item["status"]] = statuses.get(item["status"], 0) + 1
        summary = ", ".join(
            f"{count} {status}"
            for status, count in sorted(statuses.items())
        )
        self.profile_status_label.setText(
            summary or "No comparable benchmark values."
        )

    # =================================================
    # PLACEHOLDER
    # =================================================

    def create_placeholder(self, page_name):

        page = QWidget()
        layout = QVBoxLayout(page)

        layout.setContentsMargins(35, 30, 35, 30)

        title = QLabel(page_name)
        title.setObjectName("PageTitle")

        description = QLabel(
            f"The {page_name.lower()} section is under development."
        )
        description.setObjectName("Muted")

        layout.addWidget(title)
        layout.addWidget(description)
        layout.addStretch()

        return page

    # =================================================
    # NAVIGATION
    # =================================================

    def setup_tray(self):

        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(
            self.windowIcon()
            if not self.windowIcon().isNull()
            else QIcon()
        )
        self.tray_icon.setToolTip("SpeedBench")

        tray_menu = QMenu(self)
        show_action = QAction("Show SpeedBench", self)
        show_action.triggered.connect(self.show_normal)
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.force_quit)

        tray_menu.addAction(show_action)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.tray_activated)
        self.tray_icon.show()

    def tray_activated(self, reason):

        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.showNormal()
            self.activateWindow()

    def show_normal(self):

        self.showNormal()
        self.activateWindow()

    def force_quit(self):

        self.force_quit_requested = True
        self.close()

    def apply_theme(self, theme):

        self.current_theme = theme if theme in self.THEMES else "Dark"
        self.settings_store.setValue("appearance/theme", self.current_theme)
        palette = self.THEMES[self.current_theme]
        large_text = get_bool_setting(
            self.settings_store,
            "accessibility/large_text"
        )
        high_contrast = get_bool_setting(
            self.settings_store,
            "accessibility/high_contrast"
        )
        font_size = 14
        palette = dict(palette)
        if high_contrast:
            palette["border"] = "#FFFFFF" if (
                self.current_theme != "Light"
            ) else "#111318"
            palette["muted"] = "#FFFFFF" if (
                self.current_theme != "Light"
            ) else "#111318"
            palette["text"] = "#FFFFFF" if (
                self.current_theme != "Light"
            ) else "#000000"
        self.current_palette = palette
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {palette["window"]};
            }}
            QWidget {{
                color: {palette["text"]};
                font-family: Segoe UI;
                font-size: {font_size}px;
                background-color: {palette["window"]};
            }}
            QFrame#Sidebar {{
                background-color: {palette["sidebar"]};
                border-right: 1px solid {palette["border"]};
            }}
            QLabel#Logo {{
                font-size: 25px;
                font-weight: bold;
                color: {palette["title"]};
                padding: 15px;
            }}
            QLabel#PageTitle {{
                font-size: 27px;
                font-weight: bold;
                color: {palette["title"]};
            }}
            QLabel#Muted {{ color: {palette["muted"]}; }}
            QPushButton {{
                background-color: {palette["input"]};
                border: none;
                border-radius: 7px;
                padding: 12px;
                text-align: left;
            }}
            QPushButton:hover {{ background-color: {palette["hover"]}; }}
            QPushButton#ActiveNav {{
                background-color: {palette["accent"]};
                color: white;
            }}
            QPushButton#RunButton,
            QPushButton#SaveButton {{
                background-color: {palette["accent"]};
                color: white;
                font-size: 16px;
                font-weight: bold;
                padding: 16px;
                text-align: center;
            }}
            QPushButton#RunButton:hover,
            QPushButton#SaveButton:hover {{
                background-color: {palette["accent_hover"]};
            }}
            QPushButton#RunButton:disabled,
            QPushButton#UploadButton:disabled,
            QPushButton#StopButton:disabled {{
                background-color: {palette["hover"]};
                color: {palette["muted"]};
            }}
            QPushButton#UploadButton {{
                background-color: #167B55;
                color: white;
                font-size: 15px;
                font-weight: bold;
                padding: 14px;
                text-align: center;
            }}
            QPushButton#UploadButton:hover {{ background-color: #1B9869; }}
            QPushButton#StopButton {{
                background-color: #8B2F38;
                color: white;
                font-weight: bold;
                padding: 14px;
                text-align: center;
            }}
            QPushButton#StopButton:hover {{ background-color: #A83A45; }}
            QFrame#Panel {{
                background-color: {palette["panel"]};
                border: 1px solid {palette["border"]};
                border-radius: 10px;
            }}
            QTableWidget {{
                background-color: {palette["panel"]};
                alternate-background-color: {palette["input"]};
                border: 1px solid {palette["border"]};
                gridline-color: {palette["border"]};
                selection-background-color: {palette["accent"]};
                selection-color: white;
            }}
            QHeaderView::section {{
                background-color: {palette["input"]};
                color: {palette["text"]};
                padding: 8px;
                border: none;
            }}
            QComboBox {{
                background-color: {palette["input"]};
                border: 1px solid {palette["border"]};
                border-radius: 6px;
                padding: 9px;
                min-width: 130px;
                color: {palette["text"]};
            }}
            QComboBox QAbstractItemView {{
                background-color: {palette["input"]};
                selection-background-color: {palette["accent"]};
                color: {palette["text"]};
            }}
            QLineEdit {{
                background-color: {palette["code"]};
                border: 1px solid {palette["border"]};
                border-radius: 6px;
                padding: 12px;
                color: {palette["text"]};
            }}
            QScrollArea {{
                border: none;
                background-color: {palette["window"]};
            }}
            QTextEdit {{
                background-color: {palette["code"]};
                border: 1px solid {palette["border"]};
                border-radius: 7px;
                color: {palette["text"]};
                font-family: Consolas;
                font-size: 12px;
                padding: 10px;
            }}
            QProgressBar {{
                background-color: {palette["input"]};
                border: none;
                border-radius: 5px;
                height: 15px;
                text-align: center;
            }}
            QProgressBar::chunk {{
                background-color: {palette["accent"]};
                border-radius: 5px;
            }}
        """)

        if hasattr(self, "settings_page"):
            self.settings_page.apply_theme(self.current_theme, palette)

        if hasattr(self, "sorting_visualizer"):
            self.sorting_visualizer.apply_theme(palette)

        self.apply_accessibility_text(large_text)
        self.refresh_performance_chart()

    def apply_accessibility_text(self, large_text):

        scale = 1.25 if large_text else 1.0
        widgets = [self, *self.findChildren(QWidget)]

        for widget in widgets:
            current_stylesheet = widget.styleSheet()
            previous_stylesheet = getattr(
                widget,
                "_speedbench_accessibility_stylesheet",
                None
            )

            if previous_stylesheet is None or current_stylesheet != previous_stylesheet:
                widget._speedbench_accessibility_base_stylesheet = (
                    current_stylesheet
                )

            base_stylesheet = getattr(
                widget,
                "_speedbench_accessibility_base_stylesheet",
                current_stylesheet
            )
            scaled_stylesheet = re.sub(
                r"font-size:\s*([0-9]+(?:\.[0-9]+)?)px",
                lambda match: (
                    f"font-size: {float(match.group(1)) * scale:.1f}px"
                ),
                base_stylesheet
            )

            if current_stylesheet != scaled_stylesheet:
                widget.setStyleSheet(scaled_stylesheet)

            widget._speedbench_accessibility_stylesheet = (
                scaled_stylesheet
            )

    def check_for_application_updates(self):
        self.check_updates_button.setEnabled(False)
        self.check_updates_button.setText("Checking...")
        QApplication.processEvents()
        try:
            response = requests.get(
                "https://api.github.com/repos/Braydena1001/SpeedBench/releases/latest",
                timeout=15,
                headers={"Accept": "application/vnd.github+json"},
            )
            response.raise_for_status()
            release = response.json()
            latest = str(release.get("tag_name") or "").lstrip("v")
            if not latest:
                raise RuntimeError("The latest release did not include a version.")

            def version_parts(value):
                return tuple(
                    int(part)
                    for part in re.findall(r"\d+", value)
                )

            current_parts = version_parts(self.BENCHMARK_VERSION)
            latest_parts = version_parts(latest)
            if latest_parts <= current_parts:
                QMessageBox.information(
                    self,
                    "SpeedBench Is Up to Date",
                    f"Your installed version is {self.BENCHMARK_VERSION}; "
                    f"the latest release is {latest}.",
                )
                return

            confirmed = QMessageBox.question(
                self,
                "Update Available",
                f"SpeedBench {latest} is available. "
                f"You are running {self.BENCHMARK_VERSION}.\n\n"
                "Open the release page?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if confirmed == QMessageBox.StandardButton.Yes:
                webbrowser.open(
                    str(release.get("html_url")
                        or "https://github.com/Braydena1001/SpeedBench/releases")
                )
        except requests.HTTPError as error:
            if (error.response is not None
                    and error.response.status_code == 404):
                QMessageBox.information(
                    self,
                    "No Stable Release Found",
                    "GitHub has no stable SpeedBench release yet. "
                    "Publish a stable release, not a pre-release, then "
                    "check again.\n\n"
                    "https://github.com/Braydena1001/SpeedBench/releases",
                )
            else:
                QMessageBox.warning(
                    self,
                    "Update Check Failed",
                    f"Could not check for updates: {error}",
                )
        except requests.RequestException as error:
            QMessageBox.warning(
                self,
                "Update Check Failed",
                f"Could not check for updates: {error}",
            )
        except (RuntimeError, TypeError, ValueError) as error:
            QMessageBox.warning(
                self,
                "Update Check Failed",
                str(error),
            )
        finally:
            self.check_updates_button.setEnabled(True)
            self.check_updates_button.setText("Check for Updates")

    def change_page(self, index):

        self.pages.setCurrentIndex(index)
        if index == 8:
            self.refresh_process_memory()
            self.process_memory_timer.start()
        else:
            self.process_memory_timer.stop()

        if index == 2:
            self.start_hardware_monitor()
        else:
            self.stop_hardware_monitor()

        for i, button in enumerate(self.nav_buttons):

            if i == index:
                button.setObjectName("ActiveNav")

            else:
                button.setObjectName("")

            button.style().unpolish(button)
            button.style().polish(button)

        if index == 0:
            self.refresh_performance_chart()

        if index == 1:
            self.refresh_system_specs()

        if index == 5:
            self.refresh_leaderboard()

        if index == 6:
            self.refresh_history()

    def closeEvent(self, event):

        self.stop_hardware_monitor()
        close_to_tray = get_bool_setting(
            self.settings_store,
            "tray/close_to_tray"
        )
        if (
            close_to_tray
            and not getattr(self, "force_quit_requested", False)
            and hasattr(self, "tray_icon")
            and self.tray_icon.isVisible()
        ):
            event.ignore()
            self.hide()
            self.tray_icon.showMessage(
                "SpeedBench",
                "SpeedBench continues running in the system tray.",
                QSystemTrayIcon.MessageIcon.Information,
                3000
            )
            return

        if (
            self.system_info_worker is not None
            and self.system_info_worker.isRunning()
        ):
            self.close_after_system_info = True
            event.ignore()
            return

        if (
            self.gpu_discovery_worker is not None
            and self.gpu_discovery_worker.isRunning()
        ):
            self.close_after_gpu_discovery = True
            event.ignore()
            return

        if self.benchmark_runner.is_stress_running():
            self.stress_stop_requested = True
            self.close_after_stress = True
            self.benchmark_runner.stop_stress_test()
            event.ignore()
            return

        event.accept()

    # =================================================
    # FORMATTING
    # =================================================

    @staticmethod
    def get_execution_mode(thread_count):

        if thread_count == 1:
            return "Single-threaded"

        return f"Multi-threaded ({thread_count} threads)"

    @staticmethod
    def get_thread_option_label(thread_count):

        if thread_count == 1:
            return "1 thread (single-threaded)"

        return f"{thread_count} threads"

    def update_execution_mode_label(self):

        thread_count = int(self.thread_count_selector.currentData())

        self.execution_mode_label.setText(
            f"Execution mode: {self.get_execution_mode(thread_count)}"
        )

    @staticmethod
    def format_time(value):

        if value is None:
            return "No results yet"

        return f"{value:.3f} ms"


if __name__ == "__main__":

    app = QApplication(sys.argv)
    app_icon = QIcon(str(get_app_icon_path()))
    app.setWindowIcon(app_icon)

    splash_pixmap = QPixmap(520, 160)
    splash_pixmap.fill(QColor("#111318"))
    splash = QSplashScreen(splash_pixmap)
    splash.setWindowIcon(app_icon)
    splash.showMessage(
        "SpeedBench\nDetecting hardware and loading temperatures...",
        Qt.AlignmentFlag.AlignCenter,
        QColor("#E8EAF0"),
    )
    splash.show()
    app.processEvents()

    window = SpeedBench()

    def show_main_window():
        window.show()
        splash.finish(window)

    window.startup_ready.connect(show_main_window)
    window.start_initialization()
    if window.startup_complete:
        show_main_window()

    sys.exit(app.exec())
