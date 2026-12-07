
import os
import shutil
import sqlite3
import statistics

from pathlib import Path
from datetime import datetime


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

    def connect(self):

        connection = sqlite3.connect(self.database_path)

        connection.execute("PRAGMA foreign_keys = ON")

        return connection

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
        execution_mode="Single-threaded"
    ):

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
                    execution_mode
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                cpu_name,
                benchmark_date,
                warmup_runs,
                repetitions,
                execution_mode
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
                    END) AS std_sort_ms

                FROM benchmark_runs r

                JOIN benchmark_measurements m
                    ON r.id = m.run_id

                GROUP BY
                    r.id,
                    m.dataset_size

                ORDER BY
                    r.id DESC,
                    m.dataset_size ASC
            """).fetchall()

            return [dict(row) for row in rows]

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
        dataset_size=1000000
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

                ORDER BY r.id DESC
                LIMIT 1
            """, (
                cpu_name,
                dataset_size
            )).fetchone()

            return result[0] if result else None

    def get_best_merge_result(
        self,
        cpu_name,
        dataset_size=1000000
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

                ORDER BY m.time_ms ASC
                LIMIT 1
            """, (
                cpu_name,
                dataset_size
            )).fetchone()

            return result[0] if result else None

    # =================================================
    # LOCAL LEADERBOARD
    # =================================================

    def get_leaderboard(
        self,
        algorithm,
        dataset_size,
        execution_mode="Single-threaded"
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

                ORDER BY r.cpu_name
            """, (
                algorithm,
                dataset_size,
                execution_mode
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

        return leaderboard
