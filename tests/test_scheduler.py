from datetime import datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from greencompute_pk.grid.profile import ModeledProfile
from greencompute_pk.scheduler.loadshedding import OutageWindow
from greencompute_pk.scheduler.windows import (
    find_windows,
    integrate_intensity,
    intensity_at,
)

NOW = datetime(2026, 12, 26, 6, 0)  # fixed clock for deterministic tests


def flat_profile(value=100.0):
    return ModeledProfile(
        base_year=2025,
        annual_intensity_gco2e_per_kwh=value,
        hourly_intensity_gco2e_per_kwh=tuple([value] * 24),
        multipliers=tuple([1.0] * 24),
        data_type="TEST FLAT",
        notes=(),
    )


def valley_profile():
    values = [1000.0] * 24
    for h in (10, 11, 12, 13):
        values[h] = 10.0
    return ModeledProfile(
        base_year=2025,
        annual_intensity_gco2e_per_kwh=sum(values) / 24,
        hourly_intensity_gco2e_per_kwh=tuple(values),
        multipliers=tuple(v / (sum(values) / 24) for v in values),
        data_type="TEST VALLEY",
        notes=(),
    )


def test_flat_profile_any_window_is_equal():
    windows = find_windows(flat_profile(), duration=timedelta(hours=3),
                           end_by=NOW + timedelta(hours=12), now=NOW, kwh=2.0,
                           resolution_minutes=60, top=3)
    assert windows, "expected candidates"
    emissions = [w.emissions_g for w in windows]
    assert max(emissions) - min(emissions) == pytest.approx(0.0, abs=1e-6)


def test_valley_profile_picks_solar_hours():
    windows = find_windows(valley_profile(), duration=timedelta(hours=3),
                           end_by=NOW + timedelta(hours=20), now=NOW, kwh=1.0,
                           resolution_minutes=60, top=1)
    best = windows[0]
    assert best.start.hour == 10  # covers 10, 11, 12 — the full valley
    assert best.emissions_g == pytest.approx(
        best.avg_intensity_gco2e_per_kwh * 1.0
    )


def test_saving_vs_now_is_reported():
    windows = find_windows(valley_profile(), duration=timedelta(hours=2),
                           end_by=NOW + timedelta(hours=18), now=NOW, kwh=1.0,
                           resolution_minutes=60, top=1)
    assert windows[0].saving_vs_now_g > 0
    assert windows[0].saving_percent > 0


def test_deadline_infeasible_raises():
    with pytest.raises(ValueError, match="cannot finish"):
        find_windows(flat_profile(), duration=timedelta(hours=6),
                     end_by=NOW + timedelta(hours=2), now=NOW)


def test_trapezoid_exact_for_linear_segment():
    # hourly values rising by 10 g each hour; over an exact hour the integral is the average
    values = [100.0 + 10 * i for i in range(24)]
    prof = ModeledProfile(
        base_year=2025, annual_intensity_gco2e_per_kwh=sum(values) / 24,
        hourly_intensity_gco2e_per_kwh=tuple(values),
        multipliers=tuple([1.0] * 24), data_type="TEST RAMP", notes=(),
    )
    start = NOW.replace(hour=8, minute=0)
    end = start + timedelta(hours=1)
    assert integrate_intensity(prof, start, end) == pytest.approx((180.0 + 190.0) / 2.0)


def test_intensity_interpolates_between_hours():
    values = [0.0] * 24
    values[8], values[9] = 100.0, 200.0
    prof = ModeledProfile(
        base_year=2025, annual_intensity_gco2e_per_kwh=sum(values) / 24,
        hourly_intensity_gco2e_per_kwh=tuple(values),
        multipliers=tuple([1.0] * 24), data_type="TEST INTERP", notes=(),
    )
    half = NOW.replace(hour=8, minute=30)
    assert intensity_at(prof, half) == pytest.approx(150.0)


def test_load_shedding_avoid_drops_overlapping_window():
    valley = valley_profile()
    outage = OutageWindow(start=datetime(2026, 12, 26, 10, 0), end=datetime(2026, 12, 26, 13, 0),
                          label="feeder shutdown")
    windows = find_windows(valley, duration=timedelta(hours=3),
                           end_by=NOW + timedelta(hours=18), now=NOW, kwh=1.0,
                           resolution_minutes=60, outages=[outage], mode="avoid", top=1)
    assert windows
    assert windows[0].start.hour != 10
    assert not windows[0].outage_overlaps


def test_load_shedding_flag_keeps_but_annotates():
    outage = OutageWindow(start=datetime(2026, 12, 26, 10, 0), end=datetime(2026, 12, 26, 13, 0),
                          label="feeder shutdown")
    windows = find_windows(valley_profile(), duration=timedelta(hours=3),
                           end_by=NOW + timedelta(hours=18), now=NOW, kwh=1.0,
                           resolution_minutes=60, outages=[outage], mode="flag", top=3)
    flagged = [w for w in windows if w.outage_overlaps]
    assert any("feeder shutdown" in o for w in flagged for o in w.outage_overlaps)


def test_window_exactly_filling_horizon():
    windows = find_windows(flat_profile(), duration=timedelta(hours=6),
                           end_by=NOW + timedelta(hours=6), now=NOW, kwh=1.0,
                           resolution_minutes=30, top=5)
    assert len(windows) == 1
    assert windows[0].start == NOW


def test_midnight_wraparound():
    values = [1000.0] * 24
    for h in (0, 1):
        values[h] = 5.0
    prof = ModeledProfile(
        base_year=2025, annual_intensity_gco2e_per_kwh=sum(values) / 24,
        hourly_intensity_gco2e_per_kwh=tuple(values),
        multipliers=tuple([1.0] * 24), data_type="TEST WRAP", notes=(),
    )
    late = datetime(2026, 12, 26, 22, 0)
    windows = find_windows(prof, duration=timedelta(hours=1),
                           end_by=late + timedelta(hours=3), now=late, kwh=1.0,
                           resolution_minutes=60, top=1)
    assert windows[0].start.hour == 0


def test_zero_kwh_gives_zero_emissions():
    windows = find_windows(valley_profile(), duration=timedelta(hours=1),
                           end_by=NOW + timedelta(hours=5), now=NOW, kwh=0.0,
                           resolution_minutes=60, top=1)
    assert windows[0].emissions_g == pytest.approx(0.0)


def test_invalid_inputs():
    with pytest.raises(ValueError):
        find_windows(flat_profile(), duration=timedelta(0), end_by=NOW + timedelta(hours=1), now=NOW)
    with pytest.raises(ValueError):
        find_windows(flat_profile(), duration=timedelta(hours=1), end_by=NOW + timedelta(hours=2),
                     now=NOW, kwh=-1.0)
    with pytest.raises(ValueError):
        find_windows(flat_profile(), duration=timedelta(hours=1), end_by=NOW + timedelta(hours=2),
                     now=NOW, mode="explode")


@given(
    intensities=st.lists(st.floats(min_value=0.0, max_value=600.0), min_size=24, max_size=24),
    kwh=st.floats(min_value=0.1, max_value=10.0),
)
@settings(max_examples=40, deadline=None)
def test_property_best_window_not_worse_than_now(intensities, kwh):
    prof = ModeledProfile(
        base_year=2025,
        annual_intensity_gco2e_per_kwh=sum(intensities) / 24,
        hourly_intensity_gco2e_per_kwh=tuple(intensities),
        multipliers=tuple([1.0] * 24),
        data_type="PROPERTY TEST",
        notes=(),
    )
    dur = timedelta(hours=2)
    windows = find_windows(prof, duration=dur, end_by=NOW + timedelta(hours=12), now=NOW,
                           kwh=kwh, resolution_minutes=120, top=1)
    assert windows
    best = windows[0]
    avg_now, emissions_now = None, None
    horizon = integrate_intensity(prof, NOW, NOW + dur) / 2.0
    avg_now = horizon
    emissions_now = avg_now * kwh
    assert best.emissions_g <= emissions_now + 1e-6
    # invariant: math identity emissions == avg_intensity x kwh
    assert best.emissions_g == pytest.approx(best.avg_intensity_gco2e_per_kwh * kwh, rel=1e-6)
