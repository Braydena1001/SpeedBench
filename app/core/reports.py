import html
import json
from datetime import datetime


def generate_html_benchmark_report(system_info, snapshot, sensor_summary=None,
                                   environment=None, category_scores=None):
    def table(rows):
        body = "".join(
            "<tr><th>{}</th><td>{}</td></tr>".format(
                html.escape(str(key)),
                html.escape(str(value)),
            )
            for key, value in rows
        )
        return "<table>{}</table>".format(body)

    hardware_rows = [
        ("Processor", system_info.get("cpu_name", "Unknown")),
        ("Physical cores", system_info.get("physical_cores", "Unknown")),
        ("Logical threads", system_info.get("logical_threads", "Unknown")),
        ("Installed RAM", "{} GB".format(system_info.get("total_ram", "Unknown"))),
        ("Operating system", system_info.get("os_name", "Unknown")),
        ("OS version", system_info.get("os_version", "Unknown")),
        ("Architecture", system_info.get("architecture", "Unknown")),
    ]
    settings = snapshot.get("settings", {})
    settings_rows = [
        ("Theme", settings.get("theme", "Unknown")),
        ("CPU thread count", settings.get("thread_count", "Unknown")),
        ("Input pattern", settings.get("input_pattern", "Unknown")),
    ]
    result_rows = sorted(snapshot.get("results", {}).items())
    environment = environment or {}
    environment_rows = [
        ("Battery present", environment.get("battery_present", "Unknown")),
        ("Battery percent", environment.get("battery_percent", "Unknown")),
        ("AC connected", environment.get("power_plugged", "Unknown")),
        ("Power plan", environment.get("power_plan", "Unknown")),
    ]
    score_rows = [
        (
            category,
            "Not run" if score is None else "{:,.0f} pts".format(score),
        )
        for category, score in sorted((category_scores or {}).items())
    ]

    return """<!doctype html>
<html><head><meta charset="utf-8"><title>SpeedBench Report</title>
<style>
body {{ font-family: Segoe UI, Arial, sans-serif; margin: 32px; color: #1f2937; }}
h1 {{ color: #315bea; }} h2 {{ margin-top: 28px; }}
table {{ border-collapse: collapse; width: 100%; margin: 8px 0 16px; }}
th, td {{ border: 1px solid #d1d5db; padding: 8px 10px; text-align: left; }}
th {{ width: 32%; background: #f3f4f6; }}
.muted {{ color: #6b7280; }}
</style></head><body>
<h1>SpeedBench Benchmark Report</h1>
<p class="muted">Generated {generated}</p>
<h2>System</h2>{hardware}
<h2>Benchmark Settings</h2>{settings}
<h2>Environment</h2>{environment}
<h2>Category Scores (points)</h2>{scores}
<h2>Sensor Summary</h2>{sensors}
<h2>Benchmark Results</h2>{results}
</body></html>""".format(
        generated=html.escape(datetime.now().isoformat(timespec="seconds")),
        hardware=table(hardware_rows),
        settings=table(settings_rows),
        environment=table(environment_rows),
        scores=table(score_rows) if score_rows else "<p>No category scores available.</p>",
        sensors=table(sorted((sensor_summary or {}).items()))
        if sensor_summary else "<p>No sensor summary available.</p>",
        results=table(result_rows) if result_rows else "<p>No benchmark results available.</p>",
    )


def write_html_benchmark_report(file_path, system_info, snapshot,
                                sensor_summary=None, environment=None,
                                category_scores=None):
    content = generate_html_benchmark_report(
        system_info,
        snapshot,
        sensor_summary=sensor_summary,
        environment=environment,
        category_scores=category_scores,
    )
    with open(file_path, "w", encoding="utf-8") as report:
        report.write(content)
    return str(file_path)
