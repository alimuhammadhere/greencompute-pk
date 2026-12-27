import json
import sys

from typer.testing import CliRunner

from greencompute_pk.cli import app, parse_deadline, parse_duration

runner = CliRunner()


def test_version():
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "greencompute-pk" in result.output


def test_info():
    result = runner.invoke(app, ["info"])
    assert result.exit_code == 0
    assert "auto-detection" in result.output


def test_intensity_json():
    result = runner.invoke(app, ["intensity", "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["years"]["2025"] == 308.0
    assert "mix_percent" in payload["latest_mix"]


def test_intensity_single_year():
    result = runner.invoke(app, ["intensity", "--year", "2024"])
    assert result.exit_code == 0
    assert "334" in result.output


def test_schedule_json():
    result = runner.invoke(app, ["schedule", "--duration", "1h", "--deadline", "4h",
                                 "--kwh", "2", "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["windows"], "expected at least one window"
    assert payload["windows"][0]["emissions_g"] >= 0.0


def test_schedule_invalid_duration():
    result = runner.invoke(app, ["schedule", "--duration", "whenever", "--deadline", "4h"])
    assert result.exit_code != 0


def test_run_json_report_passes_through_exit_code():
    result = runner.invoke(app, [
        "run", "--tdp-watts", "10", "--sample-interval", "0.01",
        "--report", "json", "--no-gpu", "--", sys.executable, "-c", "pass",
    ])
    assert result.exit_code == 0
    # output contains our JSON (workload prints nothing)
    start = result.output.find("{")
    payload = json.loads(result.output[start:])
    assert payload["tool"] == "greencompute-pk"
    assert payload["energy_joules"] >= 0.0


def test_run_propagates_child_failure_exit_code():
    result = runner.invoke(app, [
        "run", "--report", "none", "--no-gpu", "--", sys.executable, "-c", "import sys; sys.exit(7)",
    ])
    assert result.exit_code == 7


def test_run_no_command_is_usage_error():
    result = runner.invoke(app, ["run"])
    assert result.exit_code != 0


def test_parse_duration_units():
    assert parse_duration("30s").total_seconds() == 30
    assert parse_duration("90m").total_seconds() == 5400
    assert parse_duration("3h").total_seconds() == 10800
    assert parse_duration("2d").total_seconds() == 172800
    assert parse_duration("1.5h").total_seconds() == 5400


def test_parse_deadline_relative():
    from datetime import datetime

    now = datetime(2026, 12, 26, 12, 0)
    assert parse_deadline("24h", now) > now
    assert parse_deadline("2026-12-27T00:00:00", now).day == 27
