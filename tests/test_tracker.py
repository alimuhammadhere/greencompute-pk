import pytest

from greencompute_pk import EnergyTracker, measure, track_energy


def _burn():
    total = 0
    for i in range(200_000):
        total += i * i
    return total


def test_tracker_context_manager_math():
    tracker = EnergyTracker("estimate", tdp_watts=50.0, sample_interval=0.01,
                            gpu=False, intensity_gco2e_per_kwh=100.0)
    with tracker:
        _burn()
    r = tracker.report
    assert r is not None
    assert r.energy_joules >= 0.0
    assert r.energy_kwh == pytest.approx(r.energy_joules / 3_600_000.0)
    assert r.emissions_g == pytest.approx(r.energy_kwh * 100.0 * r.pue)
    assert r.measured is False
    assert r.backend == "estimate"
    assert "ESTIMATE" in r.uncertainty_notes[0]


def test_measure_helper_exposes_report():
    with measure(backend="estimate", tdp_watts=10.0, sample_interval=0.01, gpu=False) as tracker:
        _burn()
    assert tracker.report is not None
    assert tracker.report.duration_seconds > 0


def test_decorator_attaches_last_report():
    @track_energy(backend="estimate", tdp_watts=10.0, sample_interval=0.01, gpu=False)
    def job():
        return _burn()

    job()
    assert job.last_report is not None
    assert job.last_report.energy_joules >= 0.0


def test_decorator_propagates_exceptions():
    @track_energy(backend="estimate", tdp_watts=10.0, sample_interval=0.01, gpu=False)
    def boom():
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        boom()
    assert boom.last_report is not None  # report still recorded


def test_double_start_and_early_stop():
    t = EnergyTracker("estimate", gpu=False, sample_interval=0.01)
    with pytest.raises(RuntimeError):
        t.stop()
    t.start()
    with pytest.raises(RuntimeError):
        t.start()
    t.stop()


def test_intensity_override_unverified_flag():
    t = EnergyTracker("estimate", tdp_watts=10.0, sample_interval=0.01, gpu=False,
                      intensity_gco2e_per_kwh=42.0)
    t.start()
    t.stop()
    r = t.report
    assert r is not None
    assert r.intensity_gco2e_per_kwh == 42.0
    assert "user-supplied" in r.intensity_source


def test_pue_applied():
    t = EnergyTracker("estimate", tdp_watts=10.0, sample_interval=0.01, gpu=False,
                      intensity_gco2e_per_kwh=100.0, pue=2.0)
    t.start()
    _burn()
    t.stop()
    r = t.report
    assert r.emissions_g == pytest.approx(r.energy_kwh * 100.0 * 2.0)


def test_bad_pue_rejected():
    with pytest.raises(ValueError):
        EnergyTracker("estimate", gpu=False, pue=0.0)


def test_unknown_intensity_year_surfaces(monkeypatch):
    t = EnergyTracker("estimate", tdp_watts=10.0, sample_interval=0.01, gpu=False,
                      intensity_year=1990)
    t.start()
    with pytest.raises(KeyError):
        t.stop()
