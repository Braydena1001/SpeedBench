
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal

from app.core.benchmark_patterns import BENCHMARK_INPUT_PATTERN_KEYS


class BenchmarkRunner(QObject):

    output_received = Signal(str)
    visualization_output_received = Signal(str)
    visualization_finished = Signal(bool, str)
    stress_output_received = Signal(str)
    stress_finished = Signal(bool, int)

    def __init__(self, parent=None):
        super().__init__(parent)

        # Normal benchmark process
        self.process = QProcess(self)
        self.output = ""

        self.process.readyReadStandardOutput.connect(
            self.read_output
        )

        self.process.readyReadStandardError.connect(
            self.read_error
        )

        # Separate visualization process
        self.visualization_process = QProcess(self)
        self.visualization_output = ""

        self.visualization_process.readyReadStandardOutput.connect(
            self.read_visualization_output
        )

        self.visualization_process.readyReadStandardError.connect(
            self.read_visualization_error
        )

        self.visualization_process.finished.connect(
            self.visualization_process_finished
        )

        # Separate CPU stress-test process
        self.stress_process = QProcess(self)
        self.stress_output = ""

        self.stress_process.readyReadStandardOutput.connect(
            self.read_stress_output
        )

        self.stress_process.readyReadStandardError.connect(
            self.read_stress_error
        )

        self.stress_process.finished.connect(
            self.stress_process_finished
        )

    def get_executable_path(self):

        project_folder = Path(__file__).resolve().parents[2]

        executable = (
            project_folder
            / "engine"
            / "build"
            / "Release"
            / "SpeedBenchEngine.exe"
        )

        if not executable.exists():
            raise FileNotFoundError(
                f"Benchmark executable not found: {executable}"
            )

        return executable

    # -----------------------------------------
    # NORMAL BENCHMARKING
    # -----------------------------------------

    def read_output(self):

        data = bytes(
            self.process.readAllStandardOutput()
        )

        text = data.decode(errors="replace")

        self.output += text
        self.output_received.emit(text)

    def read_error(self):

        data = bytes(
            self.process.readAllStandardError()
        )

        text = data.decode(errors="replace")

        self.output += text
        self.output_received.emit(text)

    def start(self, dataset_sizes=None, thread_count=1, input_pattern="random"):

        if self.is_running():
            raise RuntimeError(
                "The benchmark process is already running."
            )

        if self.is_stress_running():
            raise RuntimeError(
                "Cannot benchmark while a CPU stress test is running."
            )

        if self.is_visualization_running():
            raise RuntimeError(
                "Cannot benchmark while a visualization is running."
            )

        if not isinstance(thread_count, int) or not 1 <= thread_count <= 512:
            raise ValueError(
                "Thread count must be an integer between 1 and 512."
            )

        if input_pattern not in BENCHMARK_INPUT_PATTERN_KEYS:
            raise ValueError(
                f"Unsupported benchmark input pattern: {input_pattern}"
            )

        executable = self.get_executable_path()

        if not dataset_sizes:
            dataset_sizes = [
                100000,
                1000000,
                10000000
            ]

        self.output = ""

        self.process.setProgram(str(executable))

        self.process.setArguments([
            "--pattern",
            input_pattern,
            "--threads",
            str(thread_count),
            *[str(size) for size in dataset_sizes]
        ])

        self.process.start()

        if not self.process.waitForStarted(5000):
            raise RuntimeError(
                "Could not start the benchmark engine."
            )

    def is_running(self):

        return (
            self.process.state()
            != QProcess.ProcessState.NotRunning
        )

    # -----------------------------------------
    # CPU STRESS TEST
    # -----------------------------------------

    def read_stress_output(self):

        data = bytes(
            self.stress_process.readAllStandardOutput()
        )

        text = data.decode(errors="replace")

        self.stress_output += text
        self.stress_output_received.emit(text)

    def read_stress_error(self):

        data = bytes(
            self.stress_process.readAllStandardError()
        )

        text = data.decode(errors="replace")

        self.stress_output += text
        self.stress_output_received.emit(text)

    def start_stress_test(self, duration_seconds, thread_count):

        if self.is_running():
            raise RuntimeError(
                "Cannot start a CPU stress test while benchmarking."
            )

        if self.is_visualization_running():
            raise RuntimeError(
                "Cannot start a CPU stress test while a visualization is running."
            )

        if self.is_stress_running():
            raise RuntimeError(
                "A CPU stress test is already running."
            )

        if duration_seconds is not None and (
            type(duration_seconds) is not int
            or not 1 <= duration_seconds <= 86400
        ):
            raise ValueError(
                "Stress-test duration must be unlimited or between "
                "1 and 86400 seconds."
            )

        if not isinstance(thread_count, int) or not 1 <= thread_count <= 512:
            raise ValueError(
                "Thread count must be an integer between 1 and 512."
            )

        executable = self.get_executable_path()
        self.stress_output = ""
        self.stress_process.setProgram(str(executable))
        self.stress_process.setArguments([
            "--stress",
            "unlimited" if duration_seconds is None else str(duration_seconds),
            str(thread_count)
        ])
        self.stress_process.start()

        if not self.stress_process.waitForStarted(5000):
            raise RuntimeError(
                "Could not start the CPU stress test."
            )

    def stop_stress_test(self):

        if self.is_stress_running():
            self.stress_process.kill()

    def is_stress_running(self):

        return (
            self.stress_process.state()
            != QProcess.ProcessState.NotRunning
        )

    def stress_process_finished(self, exit_code, exit_status):

        self.read_stress_output()
        self.read_stress_error()

        success = (
            exit_code == 0
            and exit_status == QProcess.ExitStatus.NormalExit
        )

        self.stress_finished.emit(success, exit_code)

    # -----------------------------------------
    # VISUALIZATION PROCESS
    # -----------------------------------------

    def read_visualization_output(self):

        data = bytes(
            self.visualization_process.readAllStandardOutput()
        )

        text = data.decode(errors="replace")

        self.visualization_output += text
        self.visualization_output_received.emit(text)

    def read_visualization_error(self):

        data = bytes(
            self.visualization_process.readAllStandardError()
        )

        text = data.decode(errors="replace")

        self.visualization_output += text
        self.visualization_output_received.emit(text)

    def generate_visualization_trace(
        self,
        algorithm,
        dataset_size,
        output_path,
        input_pattern="random",
    ):

        if self.is_running() or self.is_stress_running():
            raise RuntimeError(
                "Cannot generate a visualization while another CPU task is running."
            )

        if (
            self.visualization_process.state()
            != QProcess.ProcessState.NotRunning
        ):
            raise RuntimeError(
                "A visualization process is already running."
            )

        valid_algorithms = [
            "merge",
            "quick",
            "heap",
            "std"
        ]

        if algorithm not in valid_algorithms:
            raise ValueError(
                f"Unsupported visualization algorithm: {algorithm}"
            )

        valid_sizes = [
            100000,
            1000000,
            10000000
        ]

        if dataset_size not in valid_sizes:
            raise ValueError(
                f"Unsupported dataset size: {dataset_size}"
            )

        if input_pattern not in BENCHMARK_INPUT_PATTERN_KEYS:
            raise ValueError(
                f"Unsupported benchmark input pattern: {input_pattern}"
            )

        executable = self.get_executable_path()

        output_path = Path(output_path).resolve()

        self.visualization_output = ""

        self.visualization_process.setProgram(
            str(executable)
        )

        self.visualization_process.setArguments([
            "--visualize",
            algorithm,
            str(dataset_size),
            str(output_path),
            "--pattern",
            input_pattern,
        ])

        self.visualization_process.start()

        if not self.visualization_process.waitForStarted(5000):
            raise RuntimeError(
                "Could not start the visualization engine."
            )

    def visualization_process_finished(
        self,
        exit_code,
        exit_status
    ):

        # Read any remaining output before reporting completion.
        self.read_visualization_output()
        self.read_visualization_error()

        success = (
            exit_code == 0
            and exit_status == QProcess.ExitStatus.NormalExit
        )

        message = (
            self.visualization_output
            if self.visualization_output
            else "Visualization process finished."
        )

        self.visualization_finished.emit(
            success,
            message
        )

    def is_visualization_running(self):

        return (
            self.visualization_process.state()
            != QProcess.ProcessState.NotRunning
        )
