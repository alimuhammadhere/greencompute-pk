import pytest

from greencompute_pk.grid.intensity import (
    available_years,
    get_generation_mix,
    get_intensity,
    latest_year,
    list_intensities,
)


def test_latest_year_is_2025():
    assert latest_year() == 2025


def test_ember_spot_values():
    assert get_intensity(2024).gco2e_per_kwh == pytest.approx(334.0)
    assert get_intensity(2025).gco2e_per_kwh == pytest.approx(308.0)
    assert get_intensity(2023).gco2e_per_kwh == pytest.approx(365.0)


def test_default_is_latest():
    assert get_intensity(None).year == 2025


def test_unknown_year_raises_with_guidance():
    with pytest.raises(KeyError) as exc:
        get_intensity(1999)
    assert "Available years" in str(exc.value)


def test_all_rows_carry_provenance():
    rows = list_intensities()
    assert len(rows) == 26  # 2000..2025
    assert {r.year for r in rows} == set(range(2000, 2026))
    for row in rows:
        assert "Ember" in row.source
        assert "CC BY 4.0" in row.license
        assert row.note
        assert row.gco2e_per_kwh > 0


def test_available_years_sorted():
    assert available_years() == sorted(available_years())


def test_generation_mix_2025():
    mix = get_generation_mix(2025)
    assert mix["mix_percent"]["hydro"] == pytest.approx(23.1)
    assert mix["generation_twh"] == pytest.approx(171.0)
    assert "CC BY 4.0" in mix["license"]


def test_generation_mix_defaults_to_latest():
    assert get_generation_mix(None)["year"] == 2025


def test_generation_mix_unknown_year():
    with pytest.raises(KeyError):
        get_generation_mix(2001)
