import pytest

from greencompute_pk.meters.detect import select_meters


def test_auto_falls_back_to_estimate_when_rapl_missing(tmp_path):
    sel = select_meters("auto", gpu=False, tdp_watts=25.0, powercap_root=tmp_path)
    assert sel.cpu_meter is not None
    assert sel.cpu_meter.name == "estimate"
    assert any("fell back to ESTIMATE" in n for n in sel.notes)
    assert sel.gpu_meter is None


def test_forced_rapl_fails_loudly(tmp_path):
    from greencompute_pk.meters.base import MeterUnavailable

    with pytest.raises(MeterUnavailable):
        select_meters("rapl", gpu=False, powercap_root=tmp_path)


def test_forced_estimate(tmp_path):
    sel = select_meters("estimate", gpu=False, tdp_watts=33.0)
    assert sel.cpu_meter is not None and sel.cpu_meter.name == "estimate"


def test_nvml_policy_disables_cpu(monkeypatch, tmp_path):
    monkeypatch.setitem(__import__("sys").modules, "pynvml", None)
    sel = select_meters("nvml", gpu=True, powercap_root=tmp_path)
    assert sel.cpu_meter is None
    assert sel.gpu_meter is None  # pynvml missing → disabled, with a note
    assert any("GPU meter disabled" in n for n in sel.notes)


def test_invalid_policy(tmp_path):
    with pytest.raises(ValueError):
        select_meters("magic", gpu=False, powercap_root=tmp_path)
