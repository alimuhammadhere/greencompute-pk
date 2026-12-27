import json

import pytest

from greencompute_pk.grid.profile import (
    HOURS_IN_DAY,
    compute_multipliers,
    load_profile_file,
    modeled_profile,
)


def test_bundled_profile_shape_and_normalization():
    prof = modeled_profile(2025)
    assert len(prof.hourly_intensity_gco2e_per_kwh) == HOURS_IN_DAY
    assert len(prof.multipliers) == HOURS_IN_DAY
    assert sum(prof.multipliers) == pytest.approx(HOURS_IN_DAY, abs=1e-6)
    assert "MODELED" in prof.data_type
    assert prof.annual_intensity_gco2e_per_kwh == pytest.approx(308.0)


def test_midday_cheaper_than_evening_peak():
    prof = modeled_profile(2025)
    assert prof.intensity_at_hour(12) < prof.intensity_at_hour(20)
    assert prof.intensity_at_hour(12) == pytest.approx(min(prof.hourly_intensity_gco2e_per_kwh))


def test_compute_multipliers_rejects_bad_shapes():
    with pytest.raises(ValueError):
        compute_multipliers([1.0] * 23, [0.0] * 24, 0.5, 0.1)


def test_compute_multipliers_rejects_degenerate_params():
    with pytest.raises(ValueError):
        compute_multipliers([1.0] * 24, [0.0] * 24, solar_strength=10.0, peak_strength=0.0)


def test_profile_year_anchor(monkeypatch):
    prof = modeled_profile(2024)
    assert prof.annual_intensity_gco2e_per_kwh == pytest.approx(334.0)
    # ratio between hours is shape-only, so it must match the 2025 shape
    assert prof.multipliers == pytest.approx(modeled_profile(2025).multipliers)


def test_load_user_profile_roundtrip(tmp_path):
    values = [100.0 + (i % 5) * 20 for i in range(24)]
    payload = {"base_year": 2026, "hourly_intensity_gco2e_per_kwh": values,
               "data_type": "USER TEST PROFILE"}
    path = tmp_path / "profile.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    prof = load_profile_file(path)
    assert prof.hourly_intensity_gco2e_per_kwh == tuple(values)
    assert sum(prof.multipliers) == pytest.approx(24.0, abs=1e-6)
    assert prof.data_type == "USER TEST PROFILE"


def test_load_user_profile_validation(tmp_path):
    bad_len = {"hourly_intensity_gco2e_per_kwh": [1.0] * 23}
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad_len), encoding="utf-8")
    with pytest.raises(ValueError, match="24"):
        load_profile_file(path)

    negative = {"hourly_intensity_gco2e_per_kwh": [-5.0] * 24}
    path2 = tmp_path / "neg.json"
    path2.write_text(json.dumps(negative), encoding="utf-8")
    with pytest.raises(ValueError):
        load_profile_file(path2)


def test_modeled_and_json_multipliers_agree():
    """The shipped JSON must match the deterministic model (no hand edits)."""
    import json as _json
    from importlib import resources

    ref = resources.files("greencompute_pk.grid.data").joinpath("profile_modeled.json")
    payload = _json.loads(ref.read_text(encoding="utf-8"))
    model = payload["model"]
    multipliers = compute_multipliers(
        model["solar_shape"], model["peak_shape"],
        model["solar_strength"], model["peak_strength"],
    )
    assert multipliers == pytest.approx(payload["hourly_multiplier"], abs=5e-4)
