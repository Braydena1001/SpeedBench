
import re

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator,
    model_validator,
)


# =====================================================
# ALLOWED BENCHMARK CONFIGURATION
# =====================================================

ALLOWED_DATASET_SIZES = {
    100_000,
    1_000_000,
    10_000_000,
}

ALLOWED_ALGORITHMS = {
    "Merge Sort",
    "Quick Sort",
    "Heap Sort",
    "std::sort",
    "Shell Sort",
    "Radix Sort",
    "TimSort",
}

ALLOWED_INPUT_PATTERNS = {
    "random",
    "sorted",
    "reverse-sorted",
    "nearly-sorted",
}

SINGLE_THREAD_MODE = "Single-threaded"


def execution_mode_thread_count(value):

    if value == SINGLE_THREAD_MODE:
        return 1

    match = re.fullmatch(
        r"Multi-threaded \(([1-9][0-9]*) threads\)",
        value
    )

    if not match:
        return None

    thread_count = int(match.group(1))

    if thread_count < 2 or thread_count > 512:
        return None

    return thread_count


# =====================================================
# INDIVIDUAL BENCHMARK MEASUREMENT
# =====================================================

class MeasurementInput(BaseModel):

    model_config = ConfigDict(extra="forbid")

    dataset_size: int = Field(
        gt=0,
        description="Number of integers in the dataset"
    )

    algorithm: str

    time_ms: float = Field(
        gt=0,
        le=1_000_000,
        description="Benchmark time in milliseconds"
    )

    @field_validator("dataset_size")
    @classmethod
    def validate_dataset_size(cls, value):

        if value not in ALLOWED_DATASET_SIZES:
            raise ValueError("Unsupported dataset size")

        return value

    @field_validator("algorithm")
    @classmethod
    def validate_algorithm(cls, value):

        if value not in ALLOWED_ALGORITHMS:
            raise ValueError("Unsupported sorting algorithm")

        return value


# =====================================================
# COMPLETE BENCHMARK SUBMISSION
# =====================================================

class BenchmarkSubmissionInput(BaseModel):

    model_config = ConfigDict(extra="forbid")

    cpu_name: str = Field(
        min_length=2,
        max_length=150
    )

    physical_cores: int = Field(
        gt=0,
        le=256
    )

    logical_threads: int = Field(
        gt=0,
        le=512
    )

    total_ram_gb: float = Field(
        gt=0,
        le=4096
    )

    benchmark_version: str = Field(
        min_length=1,
        max_length=30
    )

    execution_mode: str = Field(
        min_length=1,
        max_length=50
    )

    input_pattern: str = Field(
        default="random",
        min_length=1,
        max_length=30
    )

    measurements: list[MeasurementInput] = Field(
        min_length=4,
        max_length=21
    )

    @field_validator("cpu_name")
    @classmethod
    def validate_cpu_name(cls, value):

        value = value.strip()

        if not value:
            raise ValueError("CPU name cannot be empty")

        return value

    @field_validator("benchmark_version")
    @classmethod
    def validate_benchmark_version(cls, value):

        value = value.strip()

        if not value:
            raise ValueError("Benchmark version cannot be empty")

        return value

    @field_validator("execution_mode")
    @classmethod
    def validate_execution_mode(cls, value):

        value = value.strip()

        if execution_mode_thread_count(value) is None:
            raise ValueError("Unsupported benchmark execution mode")

        return value

    @field_validator("input_pattern")
    @classmethod
    def validate_input_pattern(cls, value):

        value = value.strip()

        if value not in ALLOWED_INPUT_PATTERNS:
            raise ValueError("Unsupported benchmark input pattern")

        return value

    @model_validator(mode="after")
    def validate_submission(self):

        # Logical threads cannot be fewer than physical cores.
        if self.logical_threads < self.physical_cores:
            raise ValueError(
                "Logical threads cannot be fewer than physical cores"
            )

        benchmark_threads = execution_mode_thread_count(
            self.execution_mode
        )

        if benchmark_threads > self.logical_threads:
            raise ValueError(
                "Benchmark thread count cannot exceed logical threads"
            )

        # Ensure there are no duplicate measurements.
        measurement_keys = [
            (item.dataset_size, item.algorithm)
            for item in self.measurements
        ]

        if len(measurement_keys) != len(set(measurement_keys)):
            raise ValueError("Duplicate benchmark measurements found")

        # Every selected dataset must contain all supported algorithms.
        datasets = {
            item.dataset_size
            for item in self.measurements
        }

        for dataset_size in datasets:

            algorithms = {
                item.algorithm
                for item in self.measurements
                if item.dataset_size == dataset_size
            }

            if algorithms != ALLOWED_ALGORITHMS:
                raise ValueError(
                    f"Dataset {dataset_size} must contain all four algorithms"
                )

        return self


# =====================================================
# BENCHMARK SUBMISSION RESPONSE
# =====================================================

class BenchmarkSubmissionResponse(BaseModel):

    submission_id: int

    message: str

    benchmark_version: str
