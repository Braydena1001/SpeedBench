
import os

import keyring
import requests


class SpeedBenchAPI:

    SERVICE_NAME = "SpeedBench"
    ACCOUNT_NAME = "beta_access_token"

    def __init__(
        self,
        base_url="https://speedbench-api.onrender.com",
        beta_token=None
    ):

        self.base_url = base_url.rstrip("/")
        self.timeout = 30

        # Explicit token takes priority.
        # Otherwise check Windows Credential Manager,
        # then fall back to the environment variable.

        self.beta_token = beta_token

        if not self.beta_token:
            try:
                self.beta_token = keyring.get_password(
                    self.SERVICE_NAME,
                    self.ACCOUNT_NAME
                )
            except Exception:
                self.beta_token = None

        if not self.beta_token:
            self.beta_token = os.getenv(
                "SPEEDBENCH_BETA_TOKEN"
            )

    # =================================================
    # SAVE BETA TOKEN
    # =================================================

    def save_beta_token(self, token):

        token = token.strip()

        if not token:
            raise ValueError(
                "Beta access token cannot be empty."
            )

        try:
            keyring.set_password(
                self.SERVICE_NAME,
                self.ACCOUNT_NAME,
                token
            )

            self.beta_token = token

            return True

        except Exception:
            raise RuntimeError(
                "Could not save beta access token. "
                "Check Windows Credential Manager."
            ) from None

    # =================================================
    # REMOVE BETA TOKEN
    # =================================================

    def clear_beta_token(self):

        try:
            keyring.delete_password(
                self.SERVICE_NAME,
                self.ACCOUNT_NAME
            )

        except keyring.errors.PasswordDeleteError:
            pass

        except Exception:
            raise RuntimeError(
                "Could not remove beta access token."
            ) from None

        self.beta_token = None

    # =================================================
    # CHECK TOKEN STATUS
    # =================================================

    def has_beta_token(self):

        return bool(self.beta_token)

    # =================================================
    # SERVER CONNECTION
    # =================================================

    def check_connection(self):

        try:
            response = requests.get(
                f"{self.base_url}/health",
                timeout=self.timeout
            )

            response.raise_for_status()

            return True

        except requests.RequestException:
            return False

    # =================================================
    # SUBMISSION AUTHENTICATION
    # =================================================

    def get_submission_headers(self):

        if not self.beta_token:
            raise RuntimeError(
                "Private beta access token is missing. "
                "Please enter your SpeedBench beta access key."
            )

        return {
            "X-Beta-Token": self.beta_token
        }

    # =================================================
    # SUBMIT BENCHMARK
    # =================================================

    def submit_benchmark(
        self,
        hardware,
        results,
        benchmark_version="0.3.1",
        execution_mode="Single-threaded",
        input_pattern="random",
    ):

        measurements = []

        for dataset_size, algorithms in results.items():

            for algorithm, time_ms in algorithms.items():

                measurements.append({
                    "dataset_size": dataset_size,
                    "algorithm": algorithm,
                    "time_ms": time_ms
                })

        payload = {
            "cpu_name": hardware["cpu_name"],
            "physical_cores": hardware["physical_cores"],
            "logical_threads": hardware["logical_threads"],
            "total_ram_gb": hardware["total_ram"],
            "benchmark_version": benchmark_version,
            "execution_mode": execution_mode,
            "input_pattern": input_pattern,
            "measurements": measurements
        }

        try:
            response = requests.post(
                f"{self.base_url}/submissions",
                json=payload,
                headers=self.get_submission_headers(),
                timeout=self.timeout
            )

            response.raise_for_status()

            return response.json()

        except requests.RequestException as error:
            raise RuntimeError(
                f"Could not submit benchmark: {error}"
            ) from error

    # =================================================
    # RETRIEVE GLOBAL LEADERBOARD
    # =================================================

    def get_leaderboard(
        self,
        algorithm,
        dataset_size,
        benchmark_version="0.3.1",
        execution_mode="Single-threaded",
        cpu_query="",
        minimum_cores=0,
        minimum_ram_gb=0.0,
        input_pattern="random",
    ):

        try:
            response = requests.get(
                f"{self.base_url}/leaderboard",
                params={
                    "algorithm": algorithm,
                    "dataset_size": dataset_size,
                    "benchmark_version": benchmark_version,
                    "execution_mode": execution_mode,
                    "input_pattern": input_pattern,
                    "cpu_query": cpu_query,
                    "minimum_cores": minimum_cores,
                    "minimum_ram_gb": minimum_ram_gb
                },
                timeout=self.timeout
            )

            response.raise_for_status()

            return response.json()

        except requests.RequestException as error:
            raise RuntimeError(
                f"Could not retrieve leaderboard: {error}"
            ) from error
