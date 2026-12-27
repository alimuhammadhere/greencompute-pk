import json

import pytest

from greencompute_pk.report.formats import (
    render_terminal,
    report_to_dict,
    to_csv,
    to_json,
    write_report,
)
from greencompute_pk.tracker import EnergyReport


def sample_report(measured=True):
    return EnergyReport(
        tool="greencompute-pk",
        version="0.1.0",
        measured=measured,
        backend="rapl+nvml" if measured else "estimate",
        cpu_joules=100.0,
        gpu_joules=50.0,
        energy_joules=150.0,
        energy_kwh=150.0 / 3_600_000.0,
        duration_seconds=12.5,
        pue=1.0,
        intensity_gco2e_per_kwh=308.0,
        intensity_year=2025,
        intensity_source="Ember Yearly Electricity Data (CC BY 4.0), retrieved 2026-12-26",
        intensity_note="Ember modeled lifecycle estimate",
        emissions_g=0.012833,
        emissions_kg=0.000012833,
        started_at_utc="2026-12-26T12:00:00+00:00",
        uncertainty_notes=["test note"],
        selection_notes=["CPU backend: RAPL"],
    )


def test_json_roundtrip():
    payload = json.loads(to_json(sample_report()))
    assert payload["backend"] == "rapl+nvml"
    assert payload["measured"] is True
    assert payload["uncertainty_notes"] == ["test note"]


def test_csv_contains_all_fields():
    text = to_csv(sample_report())
    for field in ("backend", "emissions_g", "intensity_gco2e_per_kwh", "uncertainty_notes"):
        assert field in text
    lines = [ln for ln in text.strip().splitlines() if ln]
    assert lines[0] == "field,value"


def test_report_to_dict_lists_not_tuples():
    d = report_to_dict(sample_report())
    assert isinstance(d["uncertainty_notes"], list)


def test_render_terminal_runs(capsys):
    render_terminal(sample_report())
    out = capsys.readouterr().out
    assert "MEASURED" in out
    assert "308" in out


def test_write_report_json_and_csv(tmp_path):
    out_json = tmp_path / "r.json"
    write_report(sample_report(), str(out_json))
    json.loads(out_json.read_text(encoding="utf-8"))
    out_csv = tmp_path / "r.csv"
    write_report(sample_report(), str(out_csv))
    assert "emissions_g" in out_csv.read_text(encoding="utf-8")


def test_write_report_bad_format(tmp_path):
    with pytest.raises(ValueError):
        write_report(sample_report(), str(tmp_path / "r.txt"), fmt="yaml")
