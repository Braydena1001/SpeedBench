
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal


class BenchmarkRunner(QObject):

    output_received = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.process = QProcess(self)
        self.output = ""

        self.process.readyReadStandardOutput.connect(
            self.read_output
        )

        self.process.readyReadStandardError.connect(
            self.read_error
        )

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

    def start(self, dataset_sizes=None):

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

        if not dataset_sizes:
            dataset_sizes = [
                100000,
                1000000,
                10000000
            ]

        self.output = ""

        self.process.setProgram(str(executable))

        self.process.setArguments([
            str(size) for size in dataset_sizes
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
