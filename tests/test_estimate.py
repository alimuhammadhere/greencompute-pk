import time

import pytest

from greencompute_pk.meters.estimate import EstimateMeter


def test_estimate_reports_power_and_never_claims_measurement(monkeypatch):
    import psutil

    monkeypatch.setattr(psutil, "cpu_percent", lambda interval=None: 100.0)
    meter = EstimateMeter(tdp_watts=100.0, idle_fraction=0.0, sample_interval=0.01)
    meter.start()
    time.sleep(0.08)
    reading = meter.stop()
    # at 100% util, P == TDP == 100 W; expect ~8 samples x 0.08-0.1 s
    assert reading.energy_joules > 3.0
    assert reading.measured is False
    assert "ESTIMATE" in reading.notes[0]


def test_idle_fraction_scales_power(monkeypatch):
    import psutil

    monkeypatch.setattr(psutil, "cpu_percent", lambda interval=None: 0.0)
    m = EstimateMeter(tdp_watts=100.0, idle_fraction=0.2, sample_interval=0.5)
    assert m._power_watts() == pytest.approx(20.0)


def test_validation():
    with pytest.raises(ValueError):
        EstimateMeter(tdp_watts=0)
    with pytest.raises(ValueError):
        EstimateMeter(idle_fraction=1.5)
    with pytest.raises(ValueError):
        EstimateMeter(sample_interval=0)


def test_stop_before_start_raises():
    from greencompute_pk.meters.base import MeterError

    with pytest.raises(MeterError):
        EstimateMeter().stop()
