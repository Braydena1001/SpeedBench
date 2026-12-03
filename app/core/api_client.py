
import requests


class SpeedBenchAPI:

    # Cloud API is now the default.
    # You can still override this URL for local development.
    def __init__(
        self,
        base_url="https://speedbench-api.onrender.com"
    ):

        self.base_url = base_url.rstrip("/")
        self.timeout = 30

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
    # SUBMIT BENCHMARK
    # =================================================

    def submit_benchmark(
        self,
        hardware,
        results,
        benchmark_version="0.1.0"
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
            "execution_mode": "Single-threaded",
            "measurements": measurements
        }

        try:

            response = requests.post(
                f"{self.base_url}/submissions",
                json=payload,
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
        benchmark_version="0.1.0"
    ):

        try:

            response = requests.get(
                f"{self.base_url}/leaderboard",
                params={
                    "algorithm": algorithm,
                    "dataset_size": dataset_size,
                    "benchmark_version": benchmark_version
                },
                timeout=self.timeout
            )

            response.raise_for_status()

            return response.json()

        except requests.RequestException as error:

            raise RuntimeError(
                f"Could not retrieve leaderboard: {error}"
            ) from error
