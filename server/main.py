
import os
import secrets
import statistics

from datetime import datetime, timezone

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Query,
    Header,
)

from sqlalchemy.orm import Session

from .database import (
    initialize_database,
    get_database,
    BenchmarkSubmission,
    BenchmarkMeasurement,
)

from .models import (
    BenchmarkSubmissionInput,
    BenchmarkSubmissionResponse,
    ALLOWED_ALGORITHMS,
    ALLOWED_DATASET_SIZES,
    ALLOWED_INPUT_PATTERNS,
    execution_mode_thread_count,
)


# =====================================================
# APPLICATION CONFIGURATION
# =====================================================

APP_NAME = "SpeedBench API"
APP_VERSION = "0.4.3"

app = FastAPI(
    title=APP_NAME,
    description="Online benchmarking API for SpeedBench.",
    version=APP_VERSION,
)


# =====================================================
# BETA AUTHENTICATION
# =====================================================

def verify_beta_token(
    x_beta_token: str = Header(default=None)
):

    expected_token = os.getenv("SPEEDBENCH_BETA_TOKEN")

    if not expected_token:

        raise HTTPException(
            status_code=503,
            detail="Beta submissions are temporarily unavailable."
        )

    if (
        not x_beta_token
        or not secrets.compare_digest(
            x_beta_token,
            expected_token
        )
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid or missing beta access token."
        )

    return True


# =====================================================
# DATABASE INITIALIZATION
# =====================================================

@app.on_event("startup")
def startup_event():

    initialize_database()


# =====================================================
# ROOT ENDPOINT
# =====================================================

@app.get("/")
def root():

    return {
        "application": APP_NAME,
        "version": APP_VERSION,
        "status": "online",
        "message": "Welcome to the SpeedBench API!"
    }


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "database": "configured"
    }


# =====================================================
# SUBMIT BENCHMARK RESULTS
# =====================================================

@app.post(
    "/submissions",
    response_model=BenchmarkSubmissionResponse,
    dependencies=[Depends(verify_beta_token)]
)
def submit_benchmark(
    submission: BenchmarkSubmissionInput,
    database: Session = Depends(get_database)
):

    try:

        database_submission = BenchmarkSubmission(
            cpu_name=submission.cpu_name,
            physical_cores=submission.physical_cores,
            logical_threads=submission.logical_threads,
            total_ram_gb=submission.total_ram_gb,
            benchmark_version=submission.benchmark_version,
            execution_mode=submission.execution_mode,
            input_pattern=submission.input_pattern,
            submission_date=datetime.now(timezone.utc),
        )

        database.add(database_submission)
        database.flush()

        for measurement in submission.measurements:

            database_measurement = BenchmarkMeasurement(
                submission_id=database_submission.id,
                dataset_size=measurement.dataset_size,
                algorithm=measurement.algorithm,
                time_ms=measurement.time_ms,
            )

            database.add(database_measurement)

        database.commit()

        return BenchmarkSubmissionResponse(
            submission_id=database_submission.id,
            message="Benchmark submitted successfully!",
            benchmark_version=submission.benchmark_version,
        )

    except Exception:

        database.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not save benchmark submission."
        )


# =====================================================
# GLOBAL LEADERBOARD
# =====================================================

@app.get("/leaderboard")
def get_leaderboard(
    algorithm: str = Query(...),
    dataset_size: int = Query(...),
    benchmark_version: str = Query(...),
    execution_mode: str = Query(
        default="Single-threaded",
        min_length=1,
        max_length=50
    ),
    input_pattern: str = Query(default="random", min_length=1, max_length=30),
    cpu_query: str = Query(default="", max_length=150),
    minimum_cores: int = Query(default=0, ge=0, le=256),
    minimum_ram_gb: float = Query(default=0, ge=0, le=4096),
    database: Session = Depends(get_database)
):

    if algorithm not in ALLOWED_ALGORITHMS:

        raise HTTPException(
            status_code=400,
            detail="Unsupported sorting algorithm."
        )

    if dataset_size not in ALLOWED_DATASET_SIZES:

        raise HTTPException(
            status_code=400,
            detail="Unsupported dataset size."
        )

    if execution_mode_thread_count(execution_mode) is None:

        raise HTTPException(
            status_code=400,
            detail="Unsupported benchmark execution mode."
        )

    if input_pattern not in ALLOWED_INPUT_PATTERNS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported benchmark input pattern."
        )

    rows = (
        database.query(
            BenchmarkSubmission.cpu_name,
            BenchmarkMeasurement.time_ms
        )
        .join(
            BenchmarkMeasurement,
            BenchmarkSubmission.id == BenchmarkMeasurement.submission_id
        )
        .filter(
            BenchmarkMeasurement.algorithm == algorithm,
            BenchmarkMeasurement.dataset_size == dataset_size,
            BenchmarkSubmission.benchmark_version == benchmark_version,
            BenchmarkSubmission.execution_mode == execution_mode,
            BenchmarkSubmission.input_pattern == input_pattern,
            BenchmarkSubmission.cpu_name.ilike(f"%{cpu_query.strip()}%"),
            BenchmarkSubmission.physical_cores >= minimum_cores,
            BenchmarkSubmission.total_ram_gb >= minimum_ram_gb,
        )
        .all()
    )

    grouped_results = {}

    for cpu_name, time_ms in rows:

        if cpu_name not in grouped_results:
            grouped_results[cpu_name] = []

        grouped_results[cpu_name].append(time_ms)

    leaderboard = []

    for cpu_name, times in grouped_results.items():

        leaderboard.append({
            "cpu_name": cpu_name,
            "median_time_ms": statistics.median(times),
            "submission_count": len(times),
        })

    leaderboard.sort(
        key=lambda result: result["median_time_ms"]
    )

    for rank, result in enumerate(leaderboard, start=1):
        result["rank"] = rank

    return {
        "algorithm": algorithm,
        "dataset_size": dataset_size,
        "benchmark_version": benchmark_version,
        "execution_mode": execution_mode,
        "input_pattern": input_pattern,
        "results": leaderboard,
    }


# =====================================================
# VIEW SUBMISSION DETAILS
# =====================================================

@app.get("/submissions/{submission_id}")
def get_submission(
    submission_id: int,
    database: Session = Depends(get_database)
):

    submission = (
        database.query(BenchmarkSubmission)
        .filter(BenchmarkSubmission.id == submission_id)
        .first()
    )

    if submission is None:

        raise HTTPException(
            status_code=404,
            detail="Submission not found."
        )

    return {
        "submission_id": submission.id,
        "cpu_name": submission.cpu_name,
        "physical_cores": submission.physical_cores,
        "logical_threads": submission.logical_threads,
        "total_ram_gb": submission.total_ram_gb,
        "benchmark_version": submission.benchmark_version,
        "execution_mode": submission.execution_mode,
        "input_pattern": submission.input_pattern,
        "submission_date": submission.submission_date,
        "measurements": [
            {
                "dataset_size": measurement.dataset_size,
                "algorithm": measurement.algorithm,
                "time_ms": measurement.time_ms,
            }
            for measurement in submission.measurements
        ],
    }
