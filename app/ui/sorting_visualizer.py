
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

from PySide6.QtCore import Qt, QTimer, QUrl, QSettings
from PySide6.QtGui import QPainter, QColor

from app.core.settings import get_bool_setting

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
        self.background_color = "#171A21"

        self.setMinimumHeight(350)

    def set_theme(self, background_color):
        self.background_color = background_color
        self.update()

    def set_data(self, values, active_indices=None, sorted_indices=None):

        self.values = values.copy()
        self.active_indices = active_indices or []
        self.sorted_indices = sorted_indices or []

        self.update()

    def paintEvent(self, event):

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.fillRect(self.rect(), QColor(self.background_color))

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

    def __init__(self):
        super().__init__()

        self.values = []
        self.current_values = []
        self.operations = []
        self.operation_counts = self.empty_operation_counts()
        self.played_operation_counts = self.empty_operation_counts()
        self.external_trace_loaded = False

        self.current_step = 0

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

    def apply_theme(self, palette):

        window = palette["window"]
        panel = palette["panel"]
        input_bg = palette["input"]
        border = palette["border"]
        text = palette["text"]
        muted = palette["muted"]
        accent = palette["accent"]
        accent_hover = palette["accent_hover"]
        hover = palette["hover"]

        self.setStyleSheet(f"""
            QLabel {{
                color: {text};
            }}
            QFrame {{
                background-color: {panel};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            QComboBox {{
                background-color: {input_bg};
                border: 1px solid {border};
                border-radius: 5px;
                padding: 7px;
                color: {text};
            }}
            QComboBox QAbstractItemView {{
                background-color: {input_bg};
                selection-background-color: {accent};
                color: {text};
            }}
            QPushButton {{
                background-color: {input_bg};
                color: {text};
                border: none;
                border-radius: 5px;
                padding: 8px 14px;
            }}
            QPushButton:hover {{
                background-color: {hover};
            }}
        """)

        for label in self.findChildren(QLabel):
            if label in (
                getattr(self, "progress_label", None),
                getattr(self, "operation_counts_label", None),
            ):
                label.setStyleSheet(f"color: {muted}; font-size: 12px;")
            elif label.text() in ("Sorting Visualizer",):
                label.setStyleSheet(
                    f"font-size: 28px; font-weight: bold; color: {text};"
                )
            elif label.text() in (
                "Generate a dataset to begin.",
                "Explore how different sorting algorithms organize data.",
            ):
                label.setStyleSheet(f"color: {muted}; font-size: 13px;")
            else:
                label.setStyleSheet(f"color: {text};")

        self.canvas.set_theme(window)
        self.update_speed()

    # ---------------------------------------------------------
    # BENCHMARK CONTEXT
    # ---------------------------------------------------------

    def set_benchmark_context(
        self,
        dataset_size,
        algorithm_name,
        results,
        input_pattern="random",
    ):
        """Display actual benchmark results alongside the visualization."""

        self.benchmark_context = {
            "dataset_size": dataset_size,
            "algorithm_name": algorithm_name,
            "input_pattern": input_pattern,
            "results": results.copy(),
        }

        sorted_results = sorted(
            results.items(),
            key=lambda item: float(item[1]),
        )

        lines = [
            f"Dataset: {dataset_size:,} elements",
            f"Input pattern: {input_pattern}",
            f"Selected algorithm: {algorithm_name}",
            "",
            "Actual benchmark execution times:",
        ]

        for rank, (name, milliseconds) in enumerate(
            sorted_results,
            start=1,
        ):
            marker = "  <-- Selected" if name == algorithm_name else ""

            lines.append(
                f"{rank}. {name}: {float(milliseconds):.3f} ms{marker}"
            )

        self.explanation_label.setText(
            "\n".join(lines)
        )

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
            "Shell Sort",
            "Radix Sort",
            "TimSort",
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

        self.operation_counts_label = QLabel()
        self.operation_counts_label.setStyleSheet("""
            color: #A0A6B5;
            font-size: 12px;
        """)
        self.operation_counts_label.setToolTip(
            "Counts are based on recorded visualization events. "
            "Each swap counts as two writes. std::sort traces expose output "
            "writes, not internal comparisons."
        )

        information_layout.addWidget(self.explanation_label)
        information_layout.addWidget(self.progress_label)
        information_layout.addWidget(self.operation_counts_label)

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
    # DATASET GENERATION
    # ---------------------------------------------------------

    def generate_dataset(self):

        self.stop_playback()

        # Return to the standalone Python-generated visualization mode.
        self.external_trace_loaded = False
        self.generate_button.setEnabled(True)
        self.algorithm_selector.setEnabled(True)
        self.dataset_selector.setEnabled(True)

        size = int(self.dataset_selector.currentText())

        self.values = [
            random.randint(10, 100)
            for _ in range(size)
        ]

        self.current_values = self.values.copy()
        self.current_step = 0

        self.generate_operations()

        self.update_visualization()

    # ---------------------------------------------------------
    # C++ TRACE LOADING
    # ---------------------------------------------------------

    def load_trace_file(self, trace_path):

        """Load a compact V2 visualization trace from SpeedBenchEngine."""

        self.stop_playback()

        trace_path = Path(trace_path)

        if not trace_path.is_file():
            raise FileNotFoundError(
                f"Visualization trace file not found: {trace_path}"
            )

        lines = trace_path.read_text(encoding="utf-8").splitlines()

        if not lines:
            raise ValueError("The visualization trace file is empty.")

        header = lines[0].split("\t")

        if len(header) != 3 or header[0] != "SPEEDBENCH_TRACE_V2":
            raise ValueError(
                "The visualization trace must use the SPEEDBENCH_TRACE_V2 format."
            )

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

        if sample_size <= 0:
            raise ValueError("The visualization trace sample size must be positive.")

        if len(lines) < 2 or not lines[1].startswith("DATA\t"):
            raise ValueError("The visualization trace is missing its initial DATA record.")

        try:
            initial_values = [
                int(value.strip())
                for value in lines[1].split("\t", 1)[1].split(",")
                if value.strip()
            ]
        except (ValueError, IndexError) as error:
            raise ValueError("The initial DATA record contains an invalid number.") from error

        if len(initial_values) != sample_size:
            raise ValueError(
                f"The DATA record contains {len(initial_values)} values; "
                f"expected {sample_size}."
            )

        parsed_operations = []

        for line_number, line in enumerate(lines[2:], start=3):

            if not line.strip():
                continue

            parts = line.split("\t")

            if len(parts) != 4:
                raise ValueError(
                    f"Invalid compact trace record on line {line_number}."
                )

            event_type = parts[0].strip()

            if event_type not in ("C", "W", "S"):
                raise ValueError(
                    f"Unknown event type '{event_type}' on line {line_number}."
                )

            try:
                index_a = int(parts[1])
                index_b = int(parts[2])
                value = int(parts[3])
            except ValueError as error:
                raise ValueError(
                    f"Invalid number in trace record on line {line_number}."
                ) from error

            if not 0 <= index_a < sample_size:
                raise ValueError(
                    f"Invalid first index on trace line {line_number}."
                )

            if event_type == "C":
                if index_b != -1 and not 0 <= index_b < sample_size:
                    raise ValueError(
                        f"Invalid comparison index on trace line {line_number}."
                    )

            elif event_type == "W":
                if index_b != -1:
                    raise ValueError(
                        f"Invalid write record on trace line {line_number}."
                    )

            elif event_type == "S":
                if not 0 <= index_b < sample_size:
                    raise ValueError(
                        f"Invalid swap index on trace line {line_number}."
                    )

            parsed_operations.append({
                "type": event_type,
                "index_a": index_a,
                "index_b": index_b,
                "value": value,
            })

        if not parsed_operations:
            raise ValueError("The visualization trace does not contain any operations.")

        self.values = initial_values
        self.current_values = initial_values.copy()
        self.operations = parsed_operations
        self.operation_counts = self.count_operations(parsed_operations)
        self.played_operation_counts = self.empty_operation_counts()
        self.current_step = 0
        self.external_trace_loaded = True
        self.trace_algorithm = algorithm_key

        # Update selectors without triggering the Python sort generators.
        algorithm_selector_was_blocked = self.algorithm_selector.blockSignals(True)
        dataset_selector_was_blocked = self.dataset_selector.blockSignals(True)

        self.algorithm_selector.setCurrentText(algorithm_names[algorithm_key])

        dataset_text = str(sample_size)
        if self.dataset_selector.findText(dataset_text) == -1:
            self.dataset_selector.addItem(dataset_text)
        self.dataset_selector.setCurrentText(dataset_text)

        self.algorithm_selector.blockSignals(algorithm_selector_was_blocked)
        self.dataset_selector.blockSignals(dataset_selector_was_blocked)

        # A loaded C++ trace must not be replaced by the standalone controls.
        self.generate_button.setEnabled(False)
        self.algorithm_selector.setEnabled(False)
        self.dataset_selector.setEnabled(False)

        self.update_visualization()
        self.explanation_label.setText(
            f"Loaded C++ {algorithm_names[algorithm_key]} trace: "
            f"{sample_size} representative values, "
            f"{len(parsed_operations):,} recorded events."
        )

    # ---------------------------------------------------------
    # OPERATION GENERATION
    # ---------------------------------------------------------

    def generate_operations(self):

        self.operations.clear()
        self.operation_counts = self.empty_operation_counts()
        self.played_operation_counts = self.empty_operation_counts()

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

        elif algorithm == "Shell Sort":

            self.shell_sort(working)

        elif algorithm == "Radix Sort":

            self.radix_sort(working)

        elif algorithm == "TimSort":

            self.tim_sort(working)

        elif algorithm == "std::sort":

            self.std_sort(working)

        else:
            raise ValueError(f"Unsupported sorting algorithm: {algorithm}")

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
        operation_type="write",
    ):

        operation = {
            "values": values.copy(),
            "active_indices": active_indices.copy(),
            "sorted_indices": (
                sorted_indices.copy()
                if sorted_indices is not None
                else []
            ),
            "explanation": explanation,
            "operation_type": operation_type,
        }
        self.operations.append(operation)
        self.adjust_operation_counts(operation, self.operation_counts, 1)

    @staticmethod
    def empty_operation_counts():
        return {
            "comparisons": 0,
            "swaps": 0,
            "writes": 0,
        }

    @staticmethod
    def adjust_operation_counts(operation, counts, direction):
        operation_type = operation.get(
            "operation_type",
            operation.get("type"),
        )

        if operation_type in ("comparison", "C"):
            counts["comparisons"] += direction
        elif operation_type in ("swap", "S"):
            indices = operation.get("active_indices")
            if indices is None:
                indices = (
                    operation.get("index_a"),
                    operation.get("index_b"),
                )
            if len(indices) >= 2 and indices[0] != indices[1]:
                counts["swaps"] += direction
                counts["writes"] += 2 * direction
        elif operation_type in ("write", "W"):
            counts["writes"] += direction

    @classmethod
    def count_operations(cls, operations):
        counts = cls.empty_operation_counts()
        for operation in operations:
            cls.adjust_operation_counts(operation, counts, 1)
        return counts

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
                    operation_type="comparison",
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
                operation_type="comparison",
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
                    operation_type="swap",
                )

        values[i + 1], values[high] = (
            values[high],
            values[i + 1],
        )

        self.record_operation(
            values,
            [i + 1, high],
            "Quick Sort: placing the pivot into its final position.",
            operation_type="swap",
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
                    operation_type="comparison",
                )

                if values[left] > values[largest]:
                    largest = left

            if right < n:

                self.record_operation(
                    values,
                    [root, right],
                    "Heap Sort: comparing a parent with its right child.",
                    operation_type="comparison",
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
                    operation_type="swap",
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
                operation_type="swap",
            )

            heapify(i, 0)

    # ---------------------------------------------------------
    # SHELL SORT
    # ---------------------------------------------------------

    def shell_sort(self, values):

        gap = len(values) // 2

        while gap > 0:

            for index in range(gap, len(values)):

                value = values[index]
                position = index

                while position >= gap:

                    self.record_operation(
                        values,
                        [position - gap, position],
                        "Shell Sort: comparing elements separated by the current gap.",
                        operation_type="comparison",
                    )

                    if values[position - gap] <= value:
                        break

                    values[position] = values[position - gap]

                    self.record_operation(
                        values,
                        [position],
                        "Shell Sort: shifting an element within its gap-sorted group.",
                    )

                    position -= gap

                if position != index:

                    values[position] = value

                    self.record_operation(
                        values,
                        [position],
                        "Shell Sort: inserting an element into its gap-sorted position.",
                    )

            gap //= 2

    # ---------------------------------------------------------
    # RADIX SORT
    # ---------------------------------------------------------

    def radix_sort(self, values):

        if len(values) < 2:
            return

        minimum = min(values)
        largest_offset = max(values) - minimum
        place = 1

        while largest_offset // place > 0:

            buckets = [[] for _ in range(10)]

            for value in values:

                digit = ((value - minimum) // place) % 10
                buckets[digit].append(value)

            sorted_values = [
                value
                for bucket in buckets
                for value in bucket
            ]

            for index, value in enumerate(sorted_values):

                if values[index] == value:
                    continue

                values[index] = value

                self.record_operation(
                    values,
                    [index],
                    f"Radix Sort: placing a value by its base-10 digit at place {place}.",
                )

            place *= 10

    # ---------------------------------------------------------
    # TIMSORT
    # ---------------------------------------------------------

    def tim_sort(self, values):

        min_run = 32
        runs = []
        start = 0

        while start < len(values):

            end = start + 1
            descending = (
                end < len(values)
                and values[end] < values[start]
            )

            if descending:
                while end < len(values) and values[end] < values[end - 1]:
                    end += 1
            else:
                while end < len(values) and values[end] >= values[end - 1]:
                    end += 1

            if descending:

                left = start
                right = end - 1

                while left < right:

                    values[left], values[right] = values[right], values[left]

                    self.record_operation(
                        values,
                        [left, right],
                        "TimSort: reversing a descending run.",
                        operation_type="swap",
                    )

                    left += 1
                    right -= 1

            run_end = min(max(end, start + min_run), len(values))

            for index in range(end, run_end):

                value = values[index]
                position = index

                while position > start:

                    self.record_operation(
                        values,
                        [position - 1, index],
                        "TimSort: comparing values while extending a run by insertion.",
                        operation_type="comparison",
                    )

                    if values[position - 1] <= value:
                        break

                    values[position] = values[position - 1]

                    self.record_operation(
                        values,
                        [position],
                        "TimSort: shifting a value to extend the sorted run.",
                    )

                    position -= 1

                if position != index:

                    values[position] = value

                    self.record_operation(
                        values,
                        [position],
                        "TimSort: inserting a value into the extended run.",
                    )

            runs.append((start, run_end))
            start = run_end

        while len(runs) > 1:

            merged_runs = []

            for run_index in range(0, len(runs), 2):

                if run_index + 1 == len(runs):
                    merged_runs.append(runs[run_index])
                    continue

                left_start, middle = runs[run_index]
                _, right_end = runs[run_index + 1]
                left = values[left_start:middle]
                right = values[middle:right_end]
                left_index = 0
                right_index = 0
                output_index = left_start

                while left_index < len(left) and right_index < len(right):

                    self.record_operation(
                        values,
                        [left_start + left_index, middle + right_index],
                        "TimSort: comparing values while merging sorted runs.",
                        operation_type="comparison",
                    )

                    if left[left_index] <= right[right_index]:
                        value = left[left_index]
                        left_index += 1
                    else:
                        value = right[right_index]
                        right_index += 1

                    values[output_index] = value

                    self.record_operation(
                        values,
                        [output_index],
                        "TimSort: writing the next value from the merged runs.",
                    )

                    output_index += 1

                while left_index < len(left):

                    values[output_index] = left[left_index]
                    left_index += 1

                    self.record_operation(
                        values,
                        [output_index],
                        "TimSort: copying the remaining value from the left run.",
                    )

                    output_index += 1

                while right_index < len(right):

                    values[output_index] = right[right_index]
                    right_index += 1

                    self.record_operation(
                        values,
                        [output_index],
                        "TimSort: copying the remaining value from the right run.",
                    )

                    output_index += 1

                merged_runs.append((left_start, right_end))

            runs = merged_runs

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

    def _describe_and_apply_trace_event(self, operation):

        """Apply one compact C++ event and return its display information."""

        event_type = operation["type"]
        index_a = operation["index_a"]
        index_b = operation["index_b"]
        value = operation["value"]
        algorithm = getattr(self, "trace_algorithm", "")

        if event_type == "C":

            active_indices = [index_a]
            if index_b >= 0:
                active_indices.append(index_b)

            if algorithm == "quick":
                explanation = (
                    f"Quick Sort: comparing index {index_a} "
                    f"against pivot value {value:,}."
                )
            elif algorithm == "heap":
                explanation = "Heap Sort: comparing elements to maintain the heap."
            else:
                explanation = "Merge Sort: comparing elements from the two sorted halves."

        elif event_type == "W":

            self.current_values[index_a] = value
            active_indices = [index_a]

            if algorithm == "std":
                explanation = (
                    "std::sort: displaying the sorted output progressively. "
                    "The C++ standard library does not expose its internal operations."
                )
            else:
                explanation = (
                    f"{self.algorithm_selector.currentText()}: "
                    f"writing {value:,} into array position {index_a}."
                )

        else:  # Swap

            self.current_values[index_a], self.current_values[index_b] = (
                self.current_values[index_b],
                self.current_values[index_a],
            )
            active_indices = [index_a, index_b]

            if algorithm == "quick":
                explanation = "Quick Sort: swapping elements during partitioning."
            else:
                explanation = "Heap Sort: swapping elements to maintain the heap or move its maximum."

        return active_indices, explanation

    def step_forward(self):

        if self.current_step >= len(self.operations):
            return

        operation = self.operations[self.current_step]

        if self.external_trace_loaded:

            active_indices, explanation = self._describe_and_apply_trace_event(operation)
            self.current_step += 1

            self.canvas.set_data(
                self.current_values,
                active_indices,
                [],
            )

            self.explanation_label.setText(explanation)

            self.play_sorting_sound({
                "values": self.current_values,
                "active_indices": active_indices,
            })

        else:

            self.current_step += 1

            self.canvas.set_data(
                operation["values"],
                operation["active_indices"],
                operation["sorted_indices"],
            )

            self.explanation_label.setText(operation["explanation"])
            self.play_sorting_sound(operation)

        self.adjust_operation_counts(
            operation,
            self.played_operation_counts,
            1,
        )
        self.update_progress()

    def step_backward(self):

        if self.current_step <= 0:
            return

        self.current_step -= 1
        if self.external_trace_loaded:
            self.played_operation_counts = self.count_operations(
                self.operations[:self.current_step]
            )
        else:
            self.adjust_operation_counts(
                self.operations[self.current_step],
                self.played_operation_counts,
                -1,
            )

        if self.external_trace_loaded:

            # Reconstruct from the initial array. This keeps the trace compact
            # and makes reverse playback deterministic without storing snapshots.
            self.current_values = self.values.copy()
            last_display = None

            for operation in self.operations[:self.current_step]:
                active_indices, explanation = self._describe_and_apply_trace_event(operation)
                last_display = (active_indices, explanation)

            if last_display is None:
                self.canvas.set_data(self.current_values)
                self.explanation_label.setText("Ready to begin sorting.")
            else:
                active_indices, explanation = last_display
                self.canvas.set_data(self.current_values, active_indices, [])
                self.explanation_label.setText(explanation)
                self.play_sorting_sound({
                    "values": self.current_values,
                    "active_indices": active_indices,
                })

        elif self.current_step == 0:

            self.canvas.set_data(self.values)
            self.explanation_label.setText("Ready to begin sorting.")

        else:

            operation = self.operations[self.current_step - 1]

            self.canvas.set_data(
                operation["values"],
                operation["active_indices"],
                operation["sorted_indices"],
            )

            self.explanation_label.setText(operation["explanation"])
            self.play_sorting_sound(operation)

        self.update_progress()

    # ---------------------------------------------------------
    # RESET
    # ---------------------------------------------------------

    def reset_visualization(self):

        self.stop_playback()

        self.current_step = 0
        self.played_operation_counts = self.empty_operation_counts()

        if self.external_trace_loaded:
            self.current_values = self.values.copy()

        # Keep externally loaded C++ operations instead of regenerating them
        # with the Python demonstration algorithms.
        if not self.external_trace_loaded:
            self.generate_operations()

        self.update_visualization()

    # ---------------------------------------------------------
    # DISPLAY UPDATES
    # ---------------------------------------------------------

    def update_visualization(self):

        display_values = (
            self.current_values
            if self.external_trace_loaded
            else self.values
        )

        self.canvas.set_data(display_values)

        self.explanation_label.setText(
            "Ready to begin sorting."
        )

        self.update_progress()

    def update_progress(self):

        self.progress_label.setText(
            f"Step {self.current_step} / {len(self.operations)}"
        )
        self.operation_counts_label.setText(
            "Comparisons: "
            f"{self.played_operation_counts['comparisons']:,} / "
            f"{self.operation_counts['comparisons']:,}  |  "
            "Swaps: "
            f"{self.played_operation_counts['swaps']:,} / "
            f"{self.operation_counts['swaps']:,}  |  "
            "Writes: "
            f"{self.played_operation_counts['writes']:,} / "
            f"{self.operation_counts['writes']:,}"
        )

    def update_speed(self):

        speed = self.speed_slider.value()

        self.speed_value_label.setText(
            f"{speed}%"
        )

        # Higher slider values mean faster playback.
        interval = 510 - (speed * 5)
        settings_store = QSettings("SpeedBench", "SpeedBench")
        reduce_motion = get_bool_setting(
            settings_store,
            "accessibility/reduce_motion"
        )
        if reduce_motion:
            interval = max(interval, 500)

        self.timer.setInterval(
            max(10, interval)
        )
