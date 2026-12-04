import random
import math
import struct
import tempfile
import wave

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QSlider,
    QFrame,
)

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QPainter, QColor

try:
    from PySide6.QtMultimedia import QSoundEffect
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False


class SortingCanvas(QWidget):

    def __init__(self):
        super().__init__()

        self.values = []
        self.active_indices = []
        self.sorted_indices = []

        self.setMinimumHeight(350)

    def set_data(self, values, active_indices=None, sorted_indices=None):

        self.values = values.copy()
        self.active_indices = active_indices or []
        self.sorted_indices = sorted_indices or []

        self.update()

    def paintEvent(self, event):

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.fillRect(self.rect(), QColor("#171A21"))

        if not self.values:
            painter.end()
            return

        width = self.width()
        height = self.height()

        bar_width = width / len(self.values)
        max_value = max(self.values) if self.values else 1

        padding = 20
        available_height = height - padding * 2

        for index, value in enumerate(self.values):

            bar_height = (value / max_value) * available_height

            x = index * bar_width
            y = height - padding - bar_height

            if index in self.active_indices:
                color = QColor("#E5A13B")

            elif index in self.sorted_indices:
                color = QColor("#45B68A")

            else:
                color = QColor("#477DE8")

            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)

            painter.drawRoundedRect(
                int(x + 1),
                int(y),
                max(1, int(bar_width - 2)),
                int(bar_height),
                2,
                2,
            )

        painter.end()


class SortingVisualizer(QWidget):

    COMPLEXITIES = {
        "Merge Sort": {
            "average": "O(n log n)",
            "worst": "O(n log n)",
        },
        "Quick Sort": {
            "average": "O(n log n)",
            "worst": "O(n²)",
        },
        "Heap Sort": {
            "average": "O(n log n)",
            "worst": "O(n log n)",
        },
        "std::sort": {
            "average": "O(n log n)",
            "worst": "O(n log n)",
        },
    }

    def __init__(self):
        super().__init__()

        self.values = []
        self.operations = []
        self.external_trace_loaded = False

        self.current_step = 0

        # Actual benchmark results supplied by the main application.
        self.benchmark_context = None

        # Audio configuration.
        self.audio_enabled = True
        self.audio_voices = []
        self.audio_voice_positions = {}

        self.audio_directory = None

        self.setup_audio()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance_animation)

        self.setup_ui()
        self.generate_dataset()

    # ---------------------------------------------------------
    # AUDIO SYSTEM
    # ---------------------------------------------------------

    def setup_audio(self):

        if not AUDIO_AVAILABLE:
            return

        try:

            # Temporary directory for generated sound files.
            self.audio_directory = tempfile.TemporaryDirectory(
                prefix="speedbench_audio_"
            )

            audio_path = Path(self.audio_directory.name)

            self.sample_rate = 22050
            self.number_of_notes = 24
            self.voices_per_note = 2

            self.audio_voices = []

            for note_index in range(self.number_of_notes):

                # Notes range from approximately 220 Hz to 880 Hz.
                frequency = 220 * (
                    2 ** (note_index / 8)
                )

                filename = audio_path / f"note_{note_index}.wav"

                self.create_tone_file(
                    filename,
                    frequency,
                )

                note_voices = []

                for voice_index in range(self.voices_per_note):

                    effect = QSoundEffect(self)

                    effect.setSource(
                        QUrl.fromLocalFile(str(filename))
                    )

                    effect.setLoopCount(1)
                    effect.setVolume(0.35)

                    note_voices.append(effect)

                self.audio_voices.append(note_voices)

                self.audio_voice_positions[note_index] = 0

        except Exception as error:

            print(f"SpeedBench audio initialization failed: {error}")

            self.audio_enabled = False
            self.audio_voices = []

    def create_tone_file(self, filename, frequency):

        sample_rate = self.sample_rate

        duration = 0.085

        total_samples = int(sample_rate * duration)

        samples = bytearray()

        for i in range(total_samples):

            time_position = i / sample_rate

            # Smooth fade at the beginning and end of each tone.
            fade_in = min(1.0, i / 150)

            fade_out = min(
                1.0,
                (total_samples - i) / 500,
            )

            envelope = min(fade_in, fade_out)

            amplitude = 10000 * envelope

            sample = amplitude * math.sin(
                2 * math.pi * frequency * time_position
            )

            samples.extend(
                struct.pack("<h", int(sample))
            )

        with wave.open(str(filename), "wb") as sound_file:

            sound_file.setnchannels(1)
            sound_file.setsampwidth(2)
            sound_file.setframerate(sample_rate)

            sound_file.writeframes(samples)

    def play_sorting_sound(self, operation):

        if not self.audio_enabled:
            return

        if not self.audio_voices:
            return

        active_indices = operation.get("active_indices", [])

        if not active_indices:
            return

        values = operation["values"]

        # Use the first active bar to determine the pitch.
        index = active_indices[0]

        if index < 0 or index >= len(values):
            return

        value = values[index]

        minimum_value = 10
        maximum_value = 100

        normalized = (
            (value - minimum_value)
            / (maximum_value - minimum_value)
        )

        normalized = max(0.0, min(1.0, normalized))

        note_index = int(
            normalized * (self.number_of_notes - 1)
        )

        note_index = max(
            0,
            min(self.number_of_notes - 1, note_index),
        )

        voices = self.audio_voices[note_index]

        # Alternate between two voices of the same pitch.
        voice_position = self.audio_voice_positions[note_index]

        effect = voices[voice_position]

        self.audio_voice_positions[note_index] = (
            voice_position + 1
        ) % len(voices)

        effect.setVolume(
            self.volume_slider.value() / 100
        )

        effect.play()

    def update_volume(self, value):

        self.volume_value_label.setText(f"{value}%")

        volume = value / 100

        for voices in self.audio_voices:

            for effect in voices:

                effect.setVolume(volume)

    def toggle_sound(self):

        self.audio_enabled = not self.audio_enabled

        if self.audio_enabled:

            self.sound_button.setText("Sound: ON")

            self.sound_button.setStyleSheet("""
                QPushButton {
                    background-color: #246B50;
                    color: white;
                    border: none;
                    border-radius: 5px;
                    padding: 8px 14px;
                }

                QPushButton:hover {
                    background-color: #318A67;
                }
            """)

        else:

            self.sound_button.setText("Sound: OFF")

            self.sound_button.setStyleSheet("""
                QPushButton {
                    background-color: #303744;
                    color: #A0A6B5;
                    border: none;
                    border-radius: 5px;
                    padding: 8px 14px;
                }

                QPushButton:hover {
                    background-color: #414B5D;
                }
            """)

    # ---------------------------------------------------------
    # USER INTERFACE
    # ---------------------------------------------------------

    def setup_ui(self):

        main_layout = QVBoxLayout(self)

        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(15)

        title = QLabel("Sorting Visualizer")

        title.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            color: white;
        """)

        description = QLabel(
            "Explore how different sorting algorithms organize data."
        )

        description.setStyleSheet("""
            font-size: 13px;
            color: #A0A6B5;
        """)

        main_layout.addWidget(title)
        main_layout.addWidget(description)

        # -----------------------------------------------------
        # SETTINGS
        # -----------------------------------------------------

        settings_frame = QFrame()

        settings_frame.setStyleSheet("""
            QFrame {
                background-color: #20242D;
                border-radius: 8px;
            }
        """)

        settings_layout = QHBoxLayout(settings_frame)

        algorithm_label = QLabel("Algorithm")
        algorithm_label.setStyleSheet("color: white;")

        self.algorithm_selector = QComboBox()

        self.algorithm_selector.addItems([
            "Merge Sort",
            "Quick Sort",
            "Heap Sort",
            "std::sort",
        ])

        self.algorithm_selector.setMinimumWidth(150)

        dataset_label = QLabel("Dataset Size")
        dataset_label.setStyleSheet("color: white;")

        self.dataset_selector = QComboBox()

        self.dataset_selector.addItems([
            "16",
            "32",
            "64",
            "128",
            "256",
        ])

        settings_layout.addWidget(algorithm_label)
        settings_layout.addWidget(self.algorithm_selector)
        settings_layout.addSpacing(20)
        settings_layout.addWidget(dataset_label)
        settings_layout.addWidget(self.dataset_selector)
        settings_layout.addStretch()

        main_layout.addWidget(settings_frame)

        # -----------------------------------------------------
        # BENCHMARK PERFORMANCE PANEL
        # -----------------------------------------------------

        benchmark_frame = QFrame()

        benchmark_frame.setStyleSheet("""
            QFrame {
                background-color: #20242D;
                border-radius: 8px;
            }
        """)

        benchmark_layout = QVBoxLayout(benchmark_frame)

        benchmark_layout.setContentsMargins(16, 12, 16, 12)
        benchmark_layout.setSpacing(7)

        benchmark_heading = QLabel("BENCHMARK PERFORMANCE")

        benchmark_heading.setStyleSheet("""
            color: #A0A6B5;
            font-size: 11px;
            font-weight: bold;
        """)

        self.benchmark_dataset_label = QLabel(
            "No benchmark data loaded."
        )

        self.benchmark_dataset_label.setStyleSheet("""
            color: white;
            font-size: 14px;
            font-weight: bold;
        """)

        self.benchmark_ranking_label = QLabel(
            "Complete a benchmark and open a trace to see performance data."
        )

        self.benchmark_ranking_label.setWordWrap(True)

        self.benchmark_ranking_label.setStyleSheet("""
            color: #D1D5DE;
            font-size: 12px;
        """)

        self.benchmark_selected_label = QLabel(
            "Selected algorithm: No benchmark data available."
        )

        self.benchmark_selected_label.setWordWrap(True)

        self.benchmark_selected_label.setStyleSheet("""
            color: #45B68A;
            font-size: 13px;
            font-weight: bold;
        """)

        self.benchmark_complexity_label = QLabel(
            "Time complexity: --"
        )

        self.benchmark_complexity_label.setStyleSheet("""
            color: #A0A6B5;
            font-size: 12px;
        """)

        self.benchmark_trace_label = QLabel(
            "Visualization trace: No trace loaded."
        )

        self.benchmark_trace_label.setStyleSheet("""
            color: #A0A6B5;
            font-size: 12px;
        """)

        self.benchmark_note_label = QLabel(
            "Benchmark times measure the full dataset. "
            "The visualization displays a representative sample."
        )

        self.benchmark_note_label.setWordWrap(True)

        self.benchmark_note_label.setStyleSheet("""
            color: #818999;
            font-size: 11px;
        """)

        benchmark_layout.addWidget(benchmark_heading)
        benchmark_layout.addWidget(self.benchmark_dataset_label)
        benchmark_layout.addWidget(self.benchmark_ranking_label)
        benchmark_layout.addWidget(self.benchmark_selected_label)
        benchmark_layout.addWidget(self.benchmark_complexity_label)
        benchmark_layout.addWidget(self.benchmark_trace_label)
        benchmark_layout.addWidget(self.benchmark_note_label)

        main_layout.addWidget(benchmark_frame)

        # -----------------------------------------------------
        # VISUALIZATION CANVAS
        # -----------------------------------------------------

        self.canvas = SortingCanvas()

        main_layout.addWidget(self.canvas, 1)

        # -----------------------------------------------------
        # OPERATION INFORMATION
        # -----------------------------------------------------

        information_frame = QFrame()

        information_frame.setStyleSheet("""
            QFrame {
                background-color: #20242D;
                border-radius: 8px;
            }
        """)

        information_layout = QVBoxLayout(information_frame)

        self.explanation_label = QLabel(
            "Generate a dataset to begin."
        )

        self.explanation_label.setWordWrap(True)

        self.explanation_label.setStyleSheet("""
            color: white;
            font-size: 14px;
            padding: 5px;
        """)

        self.progress_label = QLabel("Step 0 / 0")

        self.progress_label.setStyleSheet("""
            color: #A0A6B5;
            font-size: 12px;
        """)

        information_layout.addWidget(self.explanation_label)
        information_layout.addWidget(self.progress_label)

        main_layout.addWidget(information_frame)

        # -----------------------------------------------------
        # SPEED CONTROL
        # -----------------------------------------------------

        speed_layout = QHBoxLayout()

        speed_label = QLabel("Animation Speed")
        speed_label.setStyleSheet("color: white;")

        self.speed_slider = QSlider(Qt.Orientation.Horizontal)

        self.speed_slider.setMinimum(1)
        self.speed_slider.setMaximum(100)
        self.speed_slider.setValue(50)

        self.speed_value_label = QLabel("50%")

        self.speed_value_label.setStyleSheet("""
            color: white;
            min-width: 40px;
        """)

        speed_layout.addWidget(speed_label)
        speed_layout.addWidget(self.speed_slider)
        speed_layout.addWidget(self.speed_value_label)

        main_layout.addLayout(speed_layout)

        # -----------------------------------------------------
        # SOUND CONTROLS
        # -----------------------------------------------------

        sound_layout = QHBoxLayout()

        sound_label = QLabel("Sorting Audio")
        sound_label.setStyleSheet("color: white;")

        self.sound_button = QPushButton("Sound: ON")

        self.sound_button.setMinimumHeight(35)

        self.sound_button.setStyleSheet("""
            QPushButton {
                background-color: #246B50;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 14px;
            }

            QPushButton:hover {
                background-color: #318A67;
            }
        """)

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)

        self.volume_slider.setMinimum(0)
        self.volume_slider.setMaximum(100)
        self.volume_slider.setValue(35)

        volume_label = QLabel("Volume")

        volume_label.setStyleSheet("color: white;")

        self.volume_value_label = QLabel("35%")

        self.volume_value_label.setStyleSheet("""
            color: white;
            min-width: 40px;
        """)

        sound_layout.addWidget(sound_label)
        sound_layout.addWidget(self.sound_button)
        sound_layout.addSpacing(15)
        sound_layout.addWidget(volume_label)
        sound_layout.addWidget(self.volume_slider)
        sound_layout.addWidget(self.volume_value_label)

        main_layout.addLayout(sound_layout)

        if not AUDIO_AVAILABLE:

            self.sound_button.setEnabled(False)
            self.sound_button.setText("Audio unavailable")

        # -----------------------------------------------------
        # CONTROL BUTTONS
        # -----------------------------------------------------

        button_layout = QHBoxLayout()

        self.generate_button = QPushButton("Generate New Dataset")
        self.reset_button = QPushButton("Reset")
        self.backward_button = QPushButton("Step Back")
        self.play_button = QPushButton("Play")
        self.forward_button = QPushButton("Step Forward")

        buttons = [
            self.generate_button,
            self.reset_button,
            self.backward_button,
            self.play_button,
            self.forward_button,
        ]

        for button in buttons:

            button.setMinimumHeight(38)

            button.setStyleSheet("""
                QPushButton {
                    background-color: #303744;
                    color: white;
                    border: none;
                    border-radius: 5px;
                    padding: 8px 14px;
                }

                QPushButton:hover {
                    background-color: #414B5D;
                }

                QPushButton:pressed {
                    background-color: #477DE8;
                }
            """)

            button_layout.addWidget(button)

        main_layout.addLayout(button_layout)

        # -----------------------------------------------------
        # SIGNAL CONNECTIONS
        # -----------------------------------------------------

        self.generate_button.clicked.connect(
            self.generate_dataset
        )

        self.reset_button.clicked.connect(
            self.reset_visualization
        )

        self.backward_button.clicked.connect(
            self.step_backward
        )

        self.play_button.clicked.connect(
            self.toggle_playback
        )

        self.forward_button.clicked.connect(
            self.step_forward
        )

        self.sound_button.clicked.connect(
            self.toggle_sound
        )

        self.speed_slider.valueChanged.connect(
            self.update_speed
        )

        self.volume_slider.valueChanged.connect(
            self.update_volume
        )

        self.algorithm_selector.currentIndexChanged.connect(
            self.reset_visualization
        )

        self.dataset_selector.currentIndexChanged.connect(
            self.generate_dataset
        )

    # ---------------------------------------------------------
    # BENCHMARK PERFORMANCE DATA
    # ---------------------------------------------------------

    def set_benchmark_context(
        self,
        dataset_size,
        algorithm_name,
        results,
    ):

        """
        Attach actual benchmark results to the visualizer.

        The results dictionary contains the median execution
        times produced by the C++ benchmark engine.
        """

        self.benchmark_context = {
            "dataset_size": dataset_size,
            "algorithm_name": algorithm_name,
            "results": dict(results),
        }

        self.update_benchmark_panel()

    def update_benchmark_panel(self):

        if self.benchmark_context is None:

            self.benchmark_dataset_label.setText(
                "No benchmark data loaded."
            )

            self.benchmark_ranking_label.setText(
                "Complete a benchmark and open a trace to see performance data."
            )

            self.benchmark_selected_label.setText(
                "Selected algorithm: No benchmark data available."
            )

            self.benchmark_complexity_label.setText(
                "Time complexity: --"
            )

            if self.external_trace_loaded:

                self.benchmark_trace_label.setText(
                    f"Visualization trace: {len(self.values):,} sample values "
                    f"· {len(self.operations):,} recorded steps."
                )

            else:

                self.benchmark_trace_label.setText(
                    "Visualization trace: No C++ trace loaded."
                )

            return

        dataset_size = self.benchmark_context["dataset_size"]

        algorithm_name = self.benchmark_context["algorithm_name"]

        results = self.benchmark_context["results"]

        self.benchmark_dataset_label.setText(
            f"Dataset: {dataset_size:,} elements"
        )

        # Sort actual benchmark results from fastest to slowest.
        valid_results = []

        for name, execution_time in results.items():

            try:
                execution_time = float(execution_time)
            except (TypeError, ValueError):
                continue

            if not math.isfinite(execution_time) or execution_time <= 0:
                continue

            valid_results.append((name, execution_time))

        valid_results.sort(key=lambda item: item[1])

        if not valid_results:

            self.benchmark_ranking_label.setText(
                "No valid benchmark measurements are available."
            )

            self.benchmark_selected_label.setText(
                "Selected algorithm: No valid measurement."
            )

            return

        # Build the performance ranking.
        ranking_lines = ["Execution time ranking (median):"]

        for position, (name, execution_time) in enumerate(
            valid_results,
            start=1,
        ):

            marker = "  ★" if position == 1 else ""

            selected_marker = (
                "  ← Selected"
                if name == algorithm_name
                else ""
            )

            ranking_lines.append(
                f"{position}. {name}: {execution_time:.3f} ms"
                f"{marker}{selected_marker}"
            )

        self.benchmark_ranking_label.setText(
            "\n".join(ranking_lines)
        )

        # Find the selected algorithm's actual measurement.
        selected_time = None

        for name, execution_time in valid_results:

            if name == algorithm_name:
                selected_time = execution_time
                break

        fastest_name, fastest_time = valid_results[0]

        if selected_time is None:

            self.benchmark_selected_label.setText(
                f"Selected algorithm: {algorithm_name} "
                "has no recorded result for this dataset."
            )

        elif algorithm_name == fastest_name:

            self.benchmark_selected_label.setText(
                f"{algorithm_name}: FASTEST "
                f"({selected_time:.3f} ms)"
            )

        else:

            slowdown = selected_time / fastest_time

            percent_slower = (slowdown - 1) * 100

            self.benchmark_selected_label.setText(
                f"{algorithm_name}: {selected_time:.3f} ms — "
                f"{slowdown:.2f}× slower than {fastest_name} "
                f"({percent_slower:.1f}% longer execution time)"
            )

        # Display theoretical time complexity.
        complexity = self.COMPLEXITIES.get(
            algorithm_name,
            {
                "average": "Unknown",
                "worst": "Unknown",
            },
        )

        self.benchmark_complexity_label.setText(
            f"Time complexity — Average: {complexity['average']} "
            f"· Worst: {complexity['worst']}"
        )

        # Display trace information separately from benchmark timing.
        self.benchmark_trace_label.setText(
            f"Visualization trace: {len(self.values):,} sample values "
            f"· {len(self.operations):,} recorded steps."
        )

    # ---------------------------------------------------------
    # DATASET GENERATION
    # ---------------------------------------------------------

    def generate_dataset(self):

        self.stop_playback()

        # Return to the standalone Python-generated visualization mode.
        self.external_trace_loaded = False
        self.generate_button.setEnabled(True)
        self.algorithm_selector.setEnabled(True)
        self.dataset_selector.setEnabled(True)

        # A newly generated standalone dataset is not connected
        # to the previous C++ benchmark.
        self.benchmark_context = None

        size = int(self.dataset_selector.currentText())

        self.values = [
            random.randint(10, 100)
            for _ in range(size)
        ]

        self.current_step = 0

        self.generate_operations()

        self.update_visualization()
        self.update_benchmark_panel()

    # ---------------------------------------------------------
    # C++ TRACE LOADING
    # ---------------------------------------------------------

    def load_trace_file(self, trace_path):

        """Load a visualization trace generated by SpeedBenchEngine."""

        self.stop_playback()

        trace_path = Path(trace_path)

        if not trace_path.is_file():
            raise FileNotFoundError(
                f"Visualization trace file not found: {trace_path}"
            )

        lines = trace_path.read_text(
            encoding="utf-8"
        ).splitlines()

        if not lines:
            raise ValueError("The visualization trace file is empty.")

        header = lines[0].split("\t")

        if len(header) != 3 or header[0] != "SPEEDBENCH_TRACE_V1":
            raise ValueError("The visualization trace has an unknown format.")

        algorithm_key = header[1].strip().lower()

        try:
            sample_size = int(header[2])
        except ValueError as error:
            raise ValueError(
                "The visualization trace contains an invalid sample size."
            ) from error

        algorithm_names = {
            "merge": "Merge Sort",
            "quick": "Quick Sort",
            "heap": "Heap Sort",
            "std": "std::sort",
        }

        if algorithm_key not in algorithm_names:
            raise ValueError(
                f"Unknown algorithm in visualization trace: {algorithm_key}"
            )

        parsed_operations = []

        for line_number, line in enumerate(lines[1:], start=2):

            if not line.strip():
                continue

            parts = line.split("\t", 2)

            if len(parts) != 3:
                raise ValueError(
                    f"Invalid trace record on line {line_number}."
                )

            active_text, explanation, values_text = parts

            try:
                active_indices = (
                    [int(value) for value in active_text.split(",") if value]
                    if active_text.strip()
                    else []
                )

                values = [
                    int(value)
                    for value in values_text.split(",")
                    if value.strip()
                ]

            except ValueError as error:
                raise ValueError(
                    f"Invalid number on trace line {line_number}."
                ) from error

            if len(values) != sample_size:
                raise ValueError(
                    f"Trace line {line_number} contains {len(values)} values; "
                    f"expected {sample_size}."
                )

            if any(
                index < 0 or index >= sample_size
                for index in active_indices
            ):
                raise ValueError(
                    f"Trace line {line_number} contains an invalid active index."
                )

            parsed_operations.append({
                "values": values,
                "active_indices": active_indices,
                "sorted_indices": [],
                "explanation": explanation,
            })

        if not parsed_operations:
            raise ValueError(
                "The visualization trace does not contain any operations."
            )

        self.values = parsed_operations[0]["values"].copy()
        self.operations = parsed_operations
        self.current_step = 0
        self.external_trace_loaded = True

        # Update the selectors without triggering the Python sort generators.
        algorithm_selector_was_blocked = (
            self.algorithm_selector.blockSignals(True)
        )
        dataset_selector_was_blocked = (
            self.dataset_selector.blockSignals(True)
        )

        self.algorithm_selector.setCurrentText(
            algorithm_names[algorithm_key]
        )

        dataset_text = str(sample_size)

        if self.dataset_selector.findText(dataset_text) == -1:
            self.dataset_selector.addItem(dataset_text)

        self.dataset_selector.setCurrentText(dataset_text)

        self.algorithm_selector.blockSignals(
            algorithm_selector_was_blocked
        )
        self.dataset_selector.blockSignals(
            dataset_selector_was_blocked
        )

        # A loaded C++ trace should not be replaced accidentally by the
        # standalone Python dataset controls.
        self.generate_button.setEnabled(False)
        self.algorithm_selector.setEnabled(False)
        self.dataset_selector.setEnabled(False)

        self.update_visualization()
        self.update_benchmark_panel()

        self.explanation_label.setText(
            f"Loaded C++ {algorithm_names[algorithm_key]} trace "
            f"with {sample_size} sample values."
        )

    # ---------------------------------------------------------
    # OPERATION GENERATION
    # ---------------------------------------------------------

    def generate_operations(self):

        self.operations.clear()

        algorithm = self.algorithm_selector.currentText()

        working = self.values.copy()

        if algorithm == "Merge Sort":

            self.merge_sort(working)

        elif algorithm == "Quick Sort":

            self.quick_sort(
                working,
                0,
                len(working) - 1,
            )

        elif algorithm == "Heap Sort":

            self.heap_sort(working)

        else:

            self.std_sort(working)

        self.current_step = 0

    # ---------------------------------------------------------
    # RECORDING OPERATIONS
    # ---------------------------------------------------------

    def record_operation(
        self,
        values,
        active_indices,
        explanation,
        sorted_indices=None,
    ):

        self.operations.append({
            "values": values.copy(),
            "active_indices": active_indices.copy(),
            "sorted_indices": (
                sorted_indices.copy()
                if sorted_indices is not None
                else []
            ),
            "explanation": explanation,
        })

    # ---------------------------------------------------------
    # MERGE SORT
    # ---------------------------------------------------------

    def merge_sort(self, values):

        def merge_sort_recursive(start, end):

            if start >= end:
                return

            middle = (start + end) // 2

            merge_sort_recursive(start, middle)
            merge_sort_recursive(middle + 1, end)

            left = values[start:middle + 1]
            right = values[middle + 1:end + 1]

            i = 0
            j = 0
            k = start

            while i < len(left) and j < len(right):

                self.record_operation(
                    values,
                    [start + i, middle + 1 + j],
                    "Merge Sort: comparing two elements.",
                )

                if left[i] <= right[j]:

                    values[k] = left[i]
                    i += 1

                else:

                    values[k] = right[j]
                    j += 1

                self.record_operation(
                    values,
                    [k],
                    "Merge Sort: placing an element into its sorted position.",
                )

                k += 1

            while i < len(left):

                values[k] = left[i]

                self.record_operation(
                    values,
                    [k],
                    "Merge Sort: copying the remaining left-side element.",
                )

                i += 1
                k += 1

            while j < len(right):

                values[k] = right[j]

                self.record_operation(
                    values,
                    [k],
                    "Merge Sort: copying the remaining right-side element.",
                )

                j += 1
                k += 1

        merge_sort_recursive(0, len(values) - 1)

    # ---------------------------------------------------------
    # QUICK SORT
    # ---------------------------------------------------------

    def quick_sort(self, values, low, high):

        if low < high:

            pivot_index = self.partition(
                values,
                low,
                high,
            )

            self.quick_sort(
                values,
                low,
                pivot_index - 1,
            )

            self.quick_sort(
                values,
                pivot_index + 1,
                high,
            )

    def partition(self, values, low, high):

        pivot = values[high]

        i = low - 1

        for j in range(low, high):

            self.record_operation(
                values,
                [j, high],
                "Quick Sort: comparing an element against the pivot.",
            )

            if values[j] <= pivot:

                i += 1

                values[i], values[j] = (
                    values[j],
                    values[i],
                )

                self.record_operation(
                    values,
                    [i, j],
                    "Quick Sort: moving an element into the lower partition.",
                )

        values[i + 1], values[high] = (
            values[high],
            values[i + 1],
        )

        self.record_operation(
            values,
            [i + 1, high],
            "Quick Sort: placing the pivot into its final position.",
        )

        return i + 1

    # ---------------------------------------------------------
    # HEAP SORT
    # ---------------------------------------------------------

    def heap_sort(self, values):

        size = len(values)

        def heapify(n, root):

            largest = root

            left = 2 * root + 1
            right = 2 * root + 2

            if left < n:

                self.record_operation(
                    values,
                    [root, left],
                    "Heap Sort: comparing a parent with its left child.",
                )

                if values[left] > values[largest]:
                    largest = left

            if right < n:

                self.record_operation(
                    values,
                    [root, right],
                    "Heap Sort: comparing a parent with its right child.",
                )

                if values[right] > values[largest]:
                    largest = right

            if largest != root:

                values[root], values[largest] = (
                    values[largest],
                    values[root],
                )

                self.record_operation(
                    values,
                    [root, largest],
                    "Heap Sort: swapping elements to maintain the heap.",
                )

                heapify(n, largest)

        for i in range(size // 2 - 1, -1, -1):

            heapify(size, i)

        for i in range(size - 1, 0, -1):

            values[0], values[i] = (
                values[i],
                values[0],
            )

            self.record_operation(
                values,
                [0, i],
                "Heap Sort: moving the largest element into its final position.",
            )

            heapify(i, 0)

    # ---------------------------------------------------------
    # STD::SORT VISUALIZATION STAND-IN
    # ---------------------------------------------------------

    def std_sort(self, values):

        # Python's built-in sorted() is used as a visual stand-in.
        # This is NOT a trace of the actual C++ std::sort algorithm.

        sorted_values = sorted(values)

        for index, value in enumerate(sorted_values):

            values[index] = value

            self.record_operation(
                values,
                [index],
                "std::sort stand-in: placing the next sorted element.",
            )

    # ---------------------------------------------------------
    # PLAYBACK CONTROLS
    # ---------------------------------------------------------

    def toggle_playback(self):

        if self.timer.isActive():

            self.stop_playback()

        else:

            if not self.operations:
                return

            if self.current_step >= len(self.operations):

                self.reset_visualization()

            self.play_button.setText("Pause")

            self.update_speed()

            self.timer.start()

    def stop_playback(self):

        self.timer.stop()

        self.play_button.setText("Play")

    def advance_animation(self):

        if self.current_step >= len(self.operations):

            self.stop_playback()
            return

        self.step_forward()

        if self.current_step >= len(self.operations):

            self.stop_playback()

    def step_forward(self):

        if self.current_step >= len(self.operations):
            return

        operation = self.operations[self.current_step]

        self.current_step += 1

        self.canvas.set_data(
            operation["values"],
            operation["active_indices"],
            operation["sorted_indices"],
        )

        self.explanation_label.setText(
            operation["explanation"]
        )

        # Play the pitch associated with the active bar.
        self.play_sorting_sound(operation)

        self.update_progress()

    def step_backward(self):

        if self.current_step <= 0:
            return

        self.current_step -= 1

        if self.current_step == 0:

            self.canvas.set_data(self.values)

            self.explanation_label.setText(
                "Ready to begin sorting."
            )

        else:

            operation = self.operations[self.current_step - 1]

            self.canvas.set_data(
                operation["values"],
                operation["active_indices"],
                operation["sorted_indices"],
            )

            self.explanation_label.setText(
                operation["explanation"]
            )

            self.play_sorting_sound(operation)

        self.update_progress()

    # ---------------------------------------------------------
    # RESET
    # ---------------------------------------------------------

    def reset_visualization(self):

        self.stop_playback()

        self.current_step = 0

        # Keep externally loaded C++ operations instead of regenerating them
        # with the Python demonstration algorithms.
        if not self.external_trace_loaded:
            self.generate_operations()

        self.update_visualization()

    # ---------------------------------------------------------
    # DISPLAY UPDATES
    # ---------------------------------------------------------

    def update_visualization(self):

        self.canvas.set_data(self.values)

        self.explanation_label.setText(
            "Ready to begin sorting."
        )

        self.update_progress()
        self.update_benchmark_panel()

    def update_progress(self):

        self.progress_label.setText(
            f"Step {self.current_step} / {len(self.operations)}"
        )

    def update_speed(self):

        speed = self.speed_slider.value()

        self.speed_value_label.setText(
            f"{speed}%"
        )

        # Higher slider values mean faster playback.
        interval = 510 - (speed * 5)

        self.timer.setInterval(
            max(10, interval)
        )