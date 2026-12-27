import sys

import pytest
from tests.conftest import make_powercap_tree

from greencompute_pk.meters.base import MeterError, MeterUnavailable
from greencompute_pk.meters.rapl import RaplMeter

MAX = 2**32  # typical-ish max_energy_range_uj
# Real sysfs names use a colon (intel-rapl:0), which is illegal in Windows
# paths, so fake-sysfs fixtures use a hyphen there.
SEP = "-" if sys.platform == "win32" else ":"


def pkg(n, sub=None):
    name = f"intel-rapl{SEP}{n}"
    return name if sub is None else f"{name}{SEP}{sub}"


def test_reads_package_delta_and_sums_packages(tmp_path):
    make_powercap_tree(tmp_path, {pkg(0): (1_000_000_000, MAX), pkg(1): (500_000_000, MAX)})
    meter = RaplMeter(tmp_path)
    meter.start()
    make_powercap_tree(tmp_path, {pkg(0): (1_010_000_000, MAX), pkg(1): (505_000_000, MAX)})
    reading = meter.stop()
    # (10e6 + 5e6) microjoules = 15 joules
    assert reading.energy_joules == pytest.approx(15.0)
    assert reading.measured is True
    assert "RAPL" in reading.source


def test_subdomains_are_not_double_counted(tmp_path):
    make_powercap_tree(tmp_path, {
        pkg(0): (0, MAX),
        pkg(0, 0): (999_000_000_000, MAX),  # sub-domain: must be ignored
        pkg(0, 1): (888_000_000_000, MAX),
    })
    meter = RaplMeter(tmp_path)
    meter.start()
    make_powercap_tree(tmp_path, {
        pkg(0): (2_000_000, MAX),
        pkg(0, 0): (999_999_000_000, MAX),
        pkg(0, 1): (888_999_000_000, MAX),
    })
    assert meter.stop().energy_joules == pytest.approx(2.0)


def test_wraparound_is_handled(tmp_path):
    make_powercap_tree(tmp_path, {pkg(0): (MAX - 1_000_000, MAX)})
    meter = RaplMeter(tmp_path)
    meter.start()
    make_powercap_tree(tmp_path, {pkg(0): (1_000_000, MAX)})
    reading = meter.stop()
    assert reading.energy_joules == pytest.approx(2.0)
    assert any("wrap" in n.lower() for n in reading.notes)


def test_empty_root_falls_back_unavailable(tmp_path):
    meter = RaplMeter(tmp_path)
    with pytest.raises(MeterUnavailable):
        meter.start()


def test_garbage_counter_is_unavailable_not_silent(tmp_path):
    make_powercap_tree(tmp_path, {pkg(0): (0, MAX)})
    (tmp_path / pkg(0) / "energy_uj").write_text("not-a-number", encoding="ascii")
    with pytest.raises(MeterUnavailable):
        RaplMeter(tmp_path).start()


def test_stop_before_start_raises(tmp_path):
    with pytest.raises(MeterError):
        RaplMeter(tmp_path).stop()


def test_counter_backwards_without_range_raises(tmp_path):
    d = tmp_path / pkg(0)
    d.mkdir()
    (d / "energy_uj").write_text("1000", encoding="ascii")  # no max_energy_range_uj
    meter = RaplMeter(tmp_path)
    meter.start()
    (d / "energy_uj").write_text("500", encoding="ascii")
    with pytest.raises(MeterError):
        meter.stop()
