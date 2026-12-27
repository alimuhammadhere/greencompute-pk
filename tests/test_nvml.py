import time

import pytest
from tests.conftest import make_fake_pynvml, make_fake_pynvml_without_counters

from greencompute_pk.meters.base import MeterUnavailable
from greencompute_pk.meters.nvml import NvmlMeter


def test_counter_mode_uses_cumulative_energy(monkeypatch):
    state, _ = make_fake_pynvml(monkeypatch, count=1, total_mj=1_000_000)
    meter = NvmlMeter()
    meter.start()
    state["total_mj"] = 1_002_500_000  # +2.5e9 mJ = 2.5e6 J... check below
    reading = meter.stop()
    # delta = 1_002_500_000 - 1_000_000 = 1_001_500_000 mJ = 1_001_500 J
    assert reading.energy_joules == pytest.approx(1_001_500_000 / 1000.0)
    assert reading.measured is True
    assert "NVML" in reading.source


def test_sampling_mode_without_energy_counter(monkeypatch):
    make_fake_pynvml_without_counters(monkeypatch, count=1, power_mw=50_000)
    meter = NvmlMeter(sample_interval=0.01)
    meter.start()
    time.sleep(0.06)
    reading = meter.stop()
    assert reading.energy_joules > 0.0
    assert reading.measured is True
    assert any("rectangle" in n.lower() for n in reading.notes)


def test_multi_gpu_sums_energy(monkeypatch):
    state, fake = make_fake_pynvml(monkeypatch, count=2, total_mj=1_000_000)
    per_gpu = {"gpu-0": 1_000_000, "gpu-1": 1_000_000}
    fake.nvmlDeviceGetTotalEnergyConsumption = lambda handle: per_gpu[handle]  # type: ignore[attr-defined]
    meter = NvmlMeter()
    meter.start()
    per_gpu["gpu-0"] = 2_000_000
    per_gpu["gpu-1"] = 3_000_000
    reading = meter.stop()
    assert reading.energy_joules == pytest.approx((1_000_000 + 2_000_000) / 1000.0)


def test_gpu_index_out_of_range(monkeypatch):
    make_fake_pynvml(monkeypatch, count=1)
    with pytest.raises(MeterUnavailable, match="index"):
        NvmlMeter(device_index=3).start()


def test_no_gpus_present(monkeypatch):
    make_fake_pynvml(monkeypatch, count=0)
    with pytest.raises(MeterUnavailable, match="no NVIDIA"):
        NvmlMeter().start()


def test_missing_pynvml_is_graceful(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "pynvml", None)
    with pytest.raises(MeterUnavailable, match="nvidia-ml-py"):
        NvmlMeter().start()


def test_sample_interval_validation():
    with pytest.raises(ValueError):
        NvmlMeter(sample_interval=0)
