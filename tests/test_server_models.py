import unittest
from unittest.mock import patch

from pydantic import ValidationError
from sqlalchemy import create_engine, inspect

from server import database as server_database
from server.models import ALLOWED_ALGORITHMS, BenchmarkSubmissionInput


class BenchmarkInputPatternValidationTests(unittest.TestCase):
    def create_submission(self, input_pattern=None):
        submission = {
            "cpu_name": "Example CPU",
            "physical_cores": 8,
            "logical_threads": 16,
            "total_ram_gb": 32,
            "benchmark_version": "0.3.1",
            "execution_mode": "Single-threaded",
            "measurements": [
                {
                    "dataset_size": 100000,
                    "algorithm": algorithm,
                    "time_ms": 1.0,
                }
                for algorithm in ALLOWED_ALGORITHMS
            ],
        }
        if input_pattern is not None:
            submission["input_pattern"] = input_pattern
        return submission

    def test_input_pattern_defaults_to_random(self):
        submission = BenchmarkSubmissionInput.model_validate(
            self.create_submission()
        )

        self.assertEqual(submission.input_pattern, "random")

    def test_supported_input_pattern_is_accepted(self):
        submission = BenchmarkSubmissionInput.model_validate(
            self.create_submission("nearly-sorted")
        )

        self.assertEqual(submission.input_pattern, "nearly-sorted")

    def test_unknown_input_pattern_is_rejected(self):
        with self.assertRaises(ValidationError):
            BenchmarkSubmissionInput.model_validate(
                self.create_submission("almost-random")
            )

    def test_existing_online_database_gets_pattern_column(self):
        engine = create_engine("sqlite:///:memory:")
        with engine.begin() as connection:
            connection.exec_driver_sql("""
                CREATE TABLE benchmark_submissions (
                    id INTEGER PRIMARY KEY,
                    cpu_name VARCHAR NOT NULL,
                    physical_cores INTEGER NOT NULL,
                    logical_threads INTEGER NOT NULL,
                    total_ram_gb FLOAT NOT NULL,
                    benchmark_version VARCHAR NOT NULL,
                    execution_mode VARCHAR NOT NULL,
                    submission_date DATETIME NOT NULL
                )
            """)

        with patch.object(server_database, "engine", engine):
            server_database.initialize_database()

        columns = {
            column["name"]
            for column in inspect(engine).get_columns(
                "benchmark_submissions"
            )
        }
        self.assertIn("input_pattern", columns)
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
