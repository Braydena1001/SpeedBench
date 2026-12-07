
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal


class BenchmarkRunner(QObject):

    output_received = Signal(str)
    visualization_output_received = Signal(str)
    visualization_finished = Signal(bool, str)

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

    def start(self, dataset_sizes=None, thread_count=1):

        if self.is_running():
            raise RuntimeError(
                "The benchmark process is already running."
            )

        if not isinstance(thread_count, int) or not 1 <= thread_count <= 512:
            raise ValueError(
                "Thread count must be an integer between 1 and 512."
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
        output_path
    ):

        if self.is_running():
            raise RuntimeError(
                "Cannot generate a visualization while benchmarking."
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
            str(output_path)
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
