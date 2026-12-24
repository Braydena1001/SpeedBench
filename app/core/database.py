
import os
import shutil
import sqlite3
import statistics
import math
import json

from contextlib import contextmanager
from pathlib import Path
from datetime import datetime

from app.core.benchmark_patterns import BENCHMARK_INPUT_PATTERN_KEYS


EXPORT_FORMAT = "speedbench-local-results"
EXPORT_VERSION = 1


class SpeedBenchDatabase:

    def __init__(self):

        # Windows persistent application-data directory
        local_app_data = os.getenv("LOCALAPPDATA")

        if local_app_data:
            data_folder = Path(local_app_data) / "SpeedBench"
        else:
            # Fallback for systems without LOCALAPPDATA
            data_folder = Path.home() / ".speedbench"

        data_folder.mkdir(parents=True, exist_ok=True)

        self.database_path = data_folder / "speedbench.db"

        # Preserve an existing development database.
        project_folder = Path(__file__).resolve().parents[2]
        old_database = project_folder / "data" / "speedbench.db"

        if (
            not self.database_path.exists()
            and old_database.exists()
        ):
            shutil.copy2(
                old_database,
                self.database_path
            )

        self.create_tables()
        self.migrate_old_results()

    # =================================================
    # DATABASE CONNECTION
    # =================================================

    @contextmanager
    def connect(self):

        connection = sqlite3.connect(self.database_path)

        try:
            connection.execute("PRAGMA foreign_keys = ON")

            with connection:
                yield connection
        finally:
            connection.close()

    # =================================================
    # CREATE TABLES
    # =================================================

    def create_tables(self):

        with self.connect() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS benchmark_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cpu_name TEXT NOT NULL,
                    merge_sort_ms REAL NOT NULL,
                    std_sort_ms REAL NOT NULL,
                    dataset_size INTEGER NOT NULL,
                    repetitions INTEGER NOT NULL,
                    benchmark_date TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS benchmark_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cpu_name TEXT NOT NULL,
                    benchmark_date TEXT NOT NULL,
                    warmup_runs INTEGER NOT NULL,
                    repetitions INTEGER NOT NULL,
                    execution_mode TEXT NOT NULL,
                    physical_cores INTEGER NOT NULL DEFAULT 0,
                    total_ram_gb REAL NOT NULL DEFAULT 0,
                    os_name TEXT NOT NULL DEFAULT '',
                    input_pattern TEXT NOT NULL DEFAULT 'random',
                    legacy_source_id INTEGER UNIQUE
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS benchmark_measurements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    dataset_size INTEGER NOT NULL,
                    algorithm TEXT NOT NULL,
                    time_ms REAL NOT NULL,

                    FOREIGN KEY (run_id)
                        REFERENCES benchmark_runs(id)
                        ON DELETE CASCADE,

                    UNIQUE (run_id, dataset_size, algorithm)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS benchmark_annotations (
                    run_id INTEGER PRIMARY KEY,
                    note TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (run_id)
                        REFERENCES benchmark_runs(id)
                        ON DELETE CASCADE
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS device_benchmarks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_type TEXT NOT NULL,
                    device_name TEXT NOT NULL,
                    benchmark_date TEXT NOT NULL,
                    location TEXT NOT NULL DEFAULT '',
                    metric_one_name TEXT NOT NULL,
                    metric_one_value REAL NOT NULL,
                    metric_two_name TEXT NOT NULL DEFAULT '',
                    metric_two_value REAL,
                    details TEXT NOT NULL DEFAULT ''
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS benchmark_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    profile_date TEXT NOT NULL,
                    hardware_json TEXT NOT NULL,
                    settings_json TEXT NOT NULL,
                    results_json TEXT NOT NULL
                )
            """)

            run_columns = {
                row[1]
                for row in connection.execute(
                    "PRAGMA table_info(benchmark_runs)"
                ).fetchall()
            }
            if "physical_cores" not in run_columns:
                connection.execute("""
                    ALTER TABLE benchmark_runs
                    ADD COLUMN physical_cores INTEGER NOT NULL DEFAULT 0
                """)
            if "total_ram_gb" not in run_columns:
                connection.execute("""
                    ALTER TABLE benchmark_runs
                    ADD COLUMN total_ram_gb REAL NOT NULL DEFAULT 0
                """)
            if "os_name" not in run_columns:
                connection.execute("""
                    ALTER TABLE benchmark_runs
                    ADD COLUMN os_name TEXT NOT NULL DEFAULT ''
                """)
            if "input_pattern" not in run_columns:
                connection.execute("""
                    ALTER TABLE benchmark_runs
                    ADD COLUMN input_pattern TEXT NOT NULL DEFAULT 'random'
                """)

    # =================================================
    # MIGRATE OLD RESULTS
    # =================================================

    def migrate_old_results(self):

        with self.connect() as connection:

            old_results = connection.execute("""
                SELECT *
                FROM benchmark_results
                ORDER BY id ASC
            """).fetchall()

            for result in old_results:

                old_id = result[0]
                cpu_name = result[1]
                merge_time = result[2]
                std_time = result[3]
                dataset_size = result[4]
                repetitions = result[5]
                benchmark_date = result[6]

                connection.execute("""
                    INSERT OR IGNORE INTO benchmark_runs (
                        cpu_name,
                        benchmark_date,
                        warmup_runs,
                        repetitions,
                        execution_mode,
                        legacy_source_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    cpu_name,
                    benchmark_date,
                    0,
                    repetitions,
                    "Single-threaded",
                    old_id
                ))

                run = connection.execute("""
                    SELECT id
                    FROM benchmark_runs
                    WHERE legacy_source_id = ?
                """, (old_id,)).fetchone()

                if run is None:
                    continue

                run_id = run[0]

                connection.execute("""
                    INSERT OR IGNORE INTO benchmark_measurements (
                        run_id,
                        dataset_size,
                        algorithm,
                        time_ms
                    )
                    VALUES (?, ?, ?, ?)
                """, (
                    run_id,
                    dataset_size,
                    "Merge Sort",
                    merge_time
                ))

                connection.execute("""
                    INSERT OR IGNORE INTO benchmark_measurements (
                        run_id,
                        dataset_size,
                        algorithm,
                        time_ms
                    )
                    VALUES (?, ?, ?, ?)
                """, (
                    run_id,
                    dataset_size,
                    "std::sort",
                    std_time
                ))

    # =================================================
    # SAVE BENCHMARK RUN
    # =================================================

    def save_benchmark_run(
        self,
        cpu_name,
        results,
        warmup_runs=1,
        repetitions=5,
        execution_mode="Single-threaded",
        physical_cores=0,
        total_ram_gb=0.0,
        os_name="",
        input_pattern="random",
    ):

        if input_pattern not in BENCHMARK_INPUT_PATTERN_KEYS:
            raise ValueError(
                f"Unsupported benchmark input pattern: {input_pattern}"
            )

        benchmark_date = datetime.now().isoformat(
            timespec="seconds"
        )

        with self.connect() as connection:

            cursor = connection.execute("""
                INSERT INTO benchmark_runs (
                    cpu_name,
                    benchmark_date,
                    warmup_runs,
                    repetitions,
                    execution_mode,
                    physical_cores,
                    total_ram_gb,
                    os_name,
                    input_pattern
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                cpu_name,
                benchmark_date,
                warmup_runs,
                repetitions,
                execution_mode,
                physical_cores,
                total_ram_gb,
                os_name,
                input_pattern
            ))

            run_id = cursor.lastrowid

            for dataset_size, algorithms in results.items():

                for algorithm, time_ms in algorithms.items():

                    connection.execute("""
                        INSERT INTO benchmark_measurements (
                            run_id,
                            dataset_size,
                            algorithm,
                            time_ms
                        )
                        VALUES (?, ?, ?, ?)
                    """, (
                        run_id,
                        dataset_size,
                        algorithm,
                        time_ms
                    ))

        return run_id

    # =================================================
    # RETRIEVE BENCHMARK HISTORY
    # =================================================

    def get_all_history(self):

        with self.connect() as connection:

            connection.row_factory = sqlite3.Row

            rows = connection.execute("""
                SELECT
                    r.id AS run_id,
                    r.cpu_name,
                    r.benchmark_date,
                    r.execution_mode,
                    r.input_pattern,
                    m.dataset_size,

                    MAX(CASE
                        WHEN m.algorithm = 'Merge Sort'
                        THEN m.time_ms
                    END) AS merge_sort_ms,

                    MAX(CASE
                        WHEN m.algorithm = 'Quick Sort'
                        THEN m.time_ms
                    END) AS quick_sort_ms,

                    MAX(CASE
                        WHEN m.algorithm = 'Heap Sort'
                        THEN m.time_ms
                    END) AS heap_sort_ms,

                    MAX(CASE
                        WHEN m.algorithm = 'std::sort'
                        THEN m.time_ms
                    END) AS std_sort_ms,

                    MAX(CASE
                        WHEN m.algorithm = 'Shell Sort'
                        THEN m.time_ms
                    END) AS shell_sort_ms,

                    MAX(CASE
                        WHEN m.algorithm = 'Radix Sort'
                        THEN m.time_ms
                    END) AS radix_sort_ms,

                    MAX(CASE
                        WHEN m.algorithm = 'TimSort'
                        THEN m.time_ms
                    END) AS timsort_ms,

                    COALESCE(a.note, '') AS annotation

                FROM benchmark_runs r

                JOIN benchmark_measurements m
                    ON r.id = m.run_id

                LEFT JOIN benchmark_annotations a
                    ON r.id = a.run_id

                GROUP BY
                    r.id,
                    m.dataset_size

                ORDER BY
                    r.id DESC,
                    m.dataset_size ASC
            """).fetchall()

            return [dict(row) for row in rows]

    def export_history(self):

        with self.connect() as connection:
            runs = connection.execute("""
                SELECT
                    id,
                    cpu_name,
                    benchmark_date,
                    warmup_runs,
                    repetitions,
                    execution_mode,
                    physical_cores,
                    total_ram_gb,
                    os_name,
                    input_pattern
                FROM benchmark_runs
                ORDER BY id
            """).fetchall()

            exported_runs = []

            for (
                run_id,
                cpu_name,
                benchmark_date,
                warmup_runs,
                repetitions,
                execution_mode,
                physical_cores,
                total_ram_gb,
                os_name,
                input_pattern
            ) in runs:
                measurements = connection.execute("""
                    SELECT dataset_size, algorithm, time_ms
                    FROM benchmark_measurements
                    WHERE run_id = ?
                    ORDER BY dataset_size, algorithm
                """, (run_id,)).fetchall()

                annotation_row = connection.execute("""
                    SELECT note
                    FROM benchmark_annotations
                    WHERE run_id = ?
                """, (run_id,)).fetchone()

                annotation = (
                    annotation_row[0]
                    if annotation_row is not None
                    else ""
                )

                exported_runs.append({
                    "cpu_name": cpu_name,
                    "benchmark_date": benchmark_date,
                    "warmup_runs": warmup_runs,
                    "repetitions": repetitions,
                    "execution_mode": execution_mode,
                    "physical_cores": physical_cores,
                    "total_ram_gb": total_ram_gb,
                    "os_name": os_name,
                    "input_pattern": input_pattern,
                    "annotation": annotation,
                    "measurements": [
                        {
                            "dataset_size": dataset_size,
                            "algorithm": algorithm,
                            "time_ms": time_ms
                        }
                        for dataset_size, algorithm, time_ms in measurements
                    ]
                })

        return {
            "format": EXPORT_FORMAT,
            "version": EXPORT_VERSION,
            "runs": exported_runs
        }

    def import_history(self, payload):

        runs = self._validate_import_payload(payload)

        imported_count = 0
        skipped_count = 0

        with self.connect() as connection:
            existing_rows = connection.execute("""
                SELECT
                    r.id,
                    r.cpu_name,
                    r.benchmark_date,
                    r.warmup_runs,
                    r.repetitions,
                    r.execution_mode,
                    r.input_pattern,
                    m.dataset_size,
                    m.algorithm,
                    m.time_ms
                FROM benchmark_runs r
                JOIN benchmark_measurements m ON m.run_id = r.id
                ORDER BY r.id, m.dataset_size, m.algorithm
            """).fetchall()

            existing_signatures = self._group_run_signatures(existing_rows)

            for run in runs:
                signature = self._run_signature(run)

                if signature in existing_signatures:
                    skipped_count += 1
                    continue

                cursor = connection.execute("""
                    INSERT INTO benchmark_runs (
                        cpu_name,
                        benchmark_date,
                        warmup_runs,
                        repetitions,
                        execution_mode,
                        physical_cores,
                        total_ram_gb,
                        os_name,
                        input_pattern
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    run["cpu_name"],
                    run["benchmark_date"],
                    run["warmup_runs"],
                    run["repetitions"],
                    run["execution_mode"],
                    run["physical_cores"],
                    run["total_ram_gb"],
                    run["os_name"],
                    run["input_pattern"]
                ))

                run_id = cursor.lastrowid

                connection.executemany("""
                    INSERT INTO benchmark_measurements (
                        run_id,
                        dataset_size,
                        algorithm,
                        time_ms
                    )
                    VALUES (?, ?, ?, ?)
                """, [
                    (
                        run_id,
                        measurement["dataset_size"],
                        measurement["algorithm"],
                        measurement["time_ms"]
                    )
                    for measurement in run["measurements"]
                ])

                if run["annotation"]:
                    connection.execute("""
                        INSERT INTO benchmark_annotations (
                            run_id,
                            note,
                            updated_at
                        )
                        VALUES (?, ?, ?)
                    """, (
                        run_id,
                        run["annotation"],
                        datetime.now().isoformat(timespec="seconds")
                    ))

                existing_signatures.add(signature)
                imported_count += 1

        return imported_count, skipped_count

    @staticmethod
    def _validate_import_payload(payload):

        if not isinstance(payload, dict):
            raise ValueError("The selected file is not a valid results export.")

        if (
            payload.get("format") != EXPORT_FORMAT
            or type(payload.get("version")) is not int
            or payload.get("version") != EXPORT_VERSION
            or not isinstance(payload.get("runs"), list)
        ):
            raise ValueError(
                "The selected file is not a supported SpeedBench results "
                "export."
            )

        runs = []

        for run in payload["runs"]:
            if not isinstance(run, dict):
                raise ValueError("A benchmark run in the file is invalid.")

            cpu_name = run.get("cpu_name")
            benchmark_date = run.get("benchmark_date")
            execution_mode = run.get("execution_mode")
            warmup_runs = run.get("warmup_runs")
            repetitions = run.get("repetitions")
            measurements = run.get("measurements")
            annotation = run.get("annotation", "")
            physical_cores = run.get("physical_cores", 0)
            total_ram_gb = run.get("total_ram_gb", 0)
            os_name = run.get("os_name", "")
            input_pattern = run.get("input_pattern", "random")

            if (
                not isinstance(annotation, str)
                or type(physical_cores) is not int
                or physical_cores < 0
                or physical_cores > 256
                or isinstance(total_ram_gb, bool)
                or not isinstance(total_ram_gb, (int, float))
                or total_ram_gb < 0
                or total_ram_gb > 4096
                or not math.isfinite(float(total_ram_gb))
                or not isinstance(os_name, str)
                or not isinstance(input_pattern, str)
                or input_pattern not in BENCHMARK_INPUT_PATTERN_KEYS
            ):
                raise ValueError("Benchmark metadata in the file is invalid.")
            annotation = annotation.strip()[:2000]

            if (
                not isinstance(cpu_name, str)
                or not cpu_name.strip()
                or not isinstance(benchmark_date, str)
                or not benchmark_date.strip()
                or not isinstance(execution_mode, str)
                or not execution_mode.strip()
                or type(warmup_runs) is not int
                or warmup_runs < 0
                or type(repetitions) is not int
                or repetitions < 1
                or not isinstance(measurements, list)
                or not measurements
            ):
                raise ValueError("A benchmark run in the file is invalid.")

            normalized_measurements = []
            seen_measurements = set()

            for measurement in measurements:
                if not isinstance(measurement, dict):
                    raise ValueError(
                        "A benchmark measurement in the file is invalid."
                    )

                dataset_size = measurement.get("dataset_size")
                algorithm = measurement.get("algorithm")
                time_ms = measurement.get("time_ms")

                try:
                    normalized_time = float(time_ms)
                except (OverflowError, TypeError, ValueError):
                    normalized_time = None

                if (
                    type(dataset_size) is not int
                    or dataset_size <= 0
                    or not isinstance(algorithm, str)
                    or not algorithm.strip()
                    or isinstance(time_ms, bool)
                    or not isinstance(time_ms, (int, float))
                    or normalized_time is None
                    or not math.isfinite(normalized_time)
                    or normalized_time <= 0
                ):
                    raise ValueError(
                        "A benchmark measurement in the file is invalid."
                    )

                measurement_key = (dataset_size, algorithm)
                if measurement_key in seen_measurements:
                    raise ValueError(
                        "A benchmark run contains duplicate measurements."
                    )

                seen_measurements.add(measurement_key)
                normalized_measurements.append({
                    "dataset_size": dataset_size,
                    "algorithm": algorithm,
                    "time_ms": normalized_time
                })

            runs.append({
                "cpu_name": cpu_name,
                "benchmark_date": benchmark_date,
                "warmup_runs": warmup_runs,
                "repetitions": repetitions,
                "execution_mode": execution_mode,
                "measurements": normalized_measurements,
                "annotation": annotation,
                "physical_cores": physical_cores,
                "total_ram_gb": float(total_ram_gb),
                "os_name": os_name.strip()[:150],
                "input_pattern": input_pattern
            })

        return runs

    @staticmethod
    def _run_signature(run):

        measurements = tuple(sorted(
            (
                measurement["dataset_size"],
                measurement["algorithm"],
                measurement["time_ms"]
            )
            for measurement in run["measurements"]
        ))

        return (
            run["cpu_name"],
            run["benchmark_date"],
            run["warmup_runs"],
            run["repetitions"],
            run["execution_mode"],
            run.get("input_pattern", "random"),
            measurements
        )

    @staticmethod
    def _group_run_signatures(rows):

        grouped_runs = {}

        for (
            run_id,
            cpu_name,
            benchmark_date,
            warmup_runs,
            repetitions,
            execution_mode,
            input_pattern,
            dataset_size,
            algorithm,
            time_ms
        ) in rows:
            key = (
                run_id,
                cpu_name,
                benchmark_date,
                warmup_runs,
                repetitions,
                execution_mode,
                input_pattern
            )
            grouped_runs.setdefault(key, []).append(
                (dataset_size, algorithm, time_ms)
            )

        return {
            key[1:] + (tuple(sorted(measurements)),)
            for key, measurements in grouped_runs.items()
        }

    def get_annotation(self, run_id):

        with self.connect() as connection:
            row = connection.execute("""
                SELECT note
                FROM benchmark_annotations
                WHERE run_id = ?
            """, (run_id,)).fetchone()

        return row[0] if row is not None else ""

    def set_annotation(self, run_id, note):

        note = str(note).strip()[:2000]
        updated_at = datetime.now().isoformat(timespec="seconds")

        with self.connect() as connection:
            if note:
                connection.execute("""
                    INSERT INTO benchmark_annotations (
                        run_id,
                        note,
                        updated_at
                    )
                    VALUES (?, ?, ?)
                    ON CONFLICT(run_id) DO UPDATE SET
                        note = excluded.note,
                        updated_at = excluded.updated_at
                """, (run_id, note, updated_at))
            else:
                connection.execute("""
                    DELETE FROM benchmark_annotations
                    WHERE run_id = ?
                """, (run_id,))

    def save_device_benchmark(
        self,
        device_type,
        device_name,
        location,
        metric_one_name,
        metric_one_value,
        metric_two_name="",
        metric_two_value=None,
        details=""
    ):

        benchmark_date = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            cursor = connection.execute("""
                INSERT INTO device_benchmarks (
                    device_type,
                    device_name,
                    benchmark_date,
                    location,
                    metric_one_name,
                    metric_one_value,
                    metric_two_name,
                    metric_two_value,
                    details
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                device_type,
                device_name,
                benchmark_date,
                location,
                metric_one_name,
                metric_one_value,
                metric_two_name,
                metric_two_value,
                details
            ))
            return cursor.lastrowid

    def get_device_benchmarks(self, device_type=None):

        query = """
            SELECT
                id,
                device_type,
                device_name,
                benchmark_date,
                location,
                metric_one_name,
                metric_one_value,
                metric_two_name,
                metric_two_value,
                details
            FROM device_benchmarks
        """
        parameters = ()
        if device_type:
            query += " WHERE device_type = ?"
            parameters = (device_type,)
        query += " ORDER BY id DESC"

        with self.connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [
            {
                "id": row[0],
                "device_type": row[1],
                "device_name": row[2],
                "benchmark_date": row[3],
                "location": row[4],
                "metric_one_name": row[5],
                "metric_one_value": row[6],
                "metric_two_name": row[7],
                "metric_two_value": row[8],
                "details": row[9],
            }
            for row in rows
        ]

    def save_benchmark_profile(self, name, hardware, settings, results):
        if not str(name).strip():
            raise ValueError("Profile name cannot be empty.")
        profile_date = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            cursor = connection.execute("""
                INSERT INTO benchmark_profiles (
                    name,
                    profile_date,
                    hardware_json,
                    settings_json,
                    results_json
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                str(name).strip(),
                profile_date,
                json.dumps(hardware, sort_keys=True),
                json.dumps(settings, sort_keys=True),
                json.dumps(results, sort_keys=True),
            ))
            return cursor.lastrowid

    def get_benchmark_profiles(self):
        with self.connect() as connection:
            rows = connection.execute("""
                SELECT
                    id,
                    name,
                    profile_date,
                    hardware_json,
                    settings_json,
                    results_json
                FROM benchmark_profiles
                ORDER BY id DESC
            """).fetchall()
        return [
            {
                "id": row[0],
                "name": row[1],
                "profile_date": row[2],
                "hardware": json.loads(row[3]),
                "settings": json.loads(row[4]),
                "results": json.loads(row[5]),
            }
            for row in rows
        ]

    def rename_benchmark_profile(self, profile_id, name):
        name = str(name).strip()
        if not name:
            raise ValueError("Profile name cannot be empty.")
        with self.connect() as connection:
            cursor = connection.execute("""
                UPDATE benchmark_profiles
                SET name = ?
                WHERE id = ?
            """, (name, profile_id))
            if cursor.rowcount == 0:
                raise ValueError("Benchmark profile not found.")

    def delete_benchmark_profile(self, profile_id):
        with self.connect() as connection:
            cursor = connection.execute("""
                DELETE FROM benchmark_profiles
                WHERE id = ?
            """, (profile_id,))
            if cursor.rowcount == 0:
                raise ValueError("Benchmark profile not found.")

    def get_result_count(self):

        with self.connect() as connection:

            result = connection.execute("""
                SELECT COUNT(*)
                FROM benchmark_runs
            """).fetchone()

            return result[0]

    # =================================================
    # MERGE SORT RESULTS
    # =================================================

    def get_latest_merge_result(
        self,
        cpu_name,
        dataset_size=1000000,
        input_pattern="random",
    ):

        with self.connect() as connection:

            result = connection.execute("""
                SELECT m.time_ms

                FROM benchmark_measurements m

                JOIN benchmark_runs r
                    ON m.run_id = r.id

                WHERE
                    r.cpu_name = ?
                    AND m.dataset_size = ?
                    AND m.algorithm = 'Merge Sort'
                    AND r.input_pattern = ?

                ORDER BY r.id DESC
                LIMIT 1
            """, (
                cpu_name,
                dataset_size,
                input_pattern
            )).fetchone()

            return result[0] if result else None

    def get_best_merge_result(
        self,
        cpu_name,
        dataset_size=1000000,
        input_pattern="random",
    ):

        with self.connect() as connection:

            result = connection.execute("""
                SELECT m.time_ms

                FROM benchmark_measurements m

                JOIN benchmark_runs r
                    ON m.run_id = r.id

                WHERE
                    r.cpu_name = ?
                    AND m.dataset_size = ?
                    AND m.algorithm = 'Merge Sort'
                    AND r.input_pattern = ?

                ORDER BY m.time_ms ASC
                LIMIT 1
            """, (
                cpu_name,
                dataset_size,
                input_pattern
            )).fetchone()

            return result[0] if result else None

    # =================================================
    # LOCAL LEADERBOARD
    # =================================================

    def get_leaderboard(
        self,
        algorithm,
        dataset_size,
        execution_mode="Single-threaded",
        cpu_query="",
        minimum_cores=0,
        minimum_ram_gb=0.0,
        input_pattern="random",
    ):

        with self.connect() as connection:

            rows = connection.execute("""
                SELECT
                    r.cpu_name,
                    m.time_ms

                FROM benchmark_measurements m

                JOIN benchmark_runs r
                    ON m.run_id = r.id

                WHERE
                    m.algorithm = ?
                    AND m.dataset_size = ?
                    AND r.execution_mode = ?
                    AND r.input_pattern = ?
                    AND r.cpu_name LIKE ?
                    AND r.physical_cores >= ?
                    AND r.total_ram_gb >= ?

                ORDER BY r.cpu_name
            """, (
                algorithm,
                dataset_size,
                execution_mode,
                input_pattern,
                f"%{cpu_query.strip()}%",
                minimum_cores,
                minimum_ram_gb
            )).fetchall()

        grouped_results = {}

        for cpu_name, time_ms in rows:

            if cpu_name not in grouped_results:
                grouped_results[cpu_name] = []

            grouped_results[cpu_name].append(time_ms)

        leaderboard = []

        for cpu_name, times in grouped_results.items():

            leaderboard.append({
                "cpu_name": cpu_name,
                "median_time": statistics.median(times),
                "test_count": len(times)
            })

        leaderboard.sort(
            key=lambda result: result["median_time"]
        )

        for rank, result in enumerate(leaderboard, start=1):
            result["rank"] = rank
            if len(leaderboard) == 1:
                result["percentile"] = 100.0
            else:
                result["percentile"] = (
                    100.0
                    * (len(leaderboard) - rank)
                    / (len(leaderboard) - 1)
                )

        return leaderboard
