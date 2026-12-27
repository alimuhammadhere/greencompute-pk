"""Pakistan grid carbon intensity — versioned, sourced data.

Values come from Ember Yearly Electricity Data (CC BY 4.0), bundled under
``grid/data/`` so the library makes **no network calls**. Every access returns
a :class:`GridIntensity` carrying the source, license, retrieval date and an
uncertainty note — callers should surface these, not strip them.

These are Ember's modeled full-lifecycle estimates, not measurements. See
``data/SOURCES.md`` and METHODOLOGY.md §4.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from typing import Any

_DATA_PACKAGE = "greencompute_pk.grid.data"
_INTENSITY_FILE = "pak_grid_intensity.json"
_MIX_FILE = "pak_generation_mix.json"


@dataclass(frozen=True)
class GridIntensity:
    """Carbon intensity for one year, with provenance."""

    year: int
    gco2e_per_kwh: float
    source: str
    license: str
    retrieved: str
    note: str


def _load_json(filename: str) -> dict[str, Any]:
    ref = resources.files(_DATA_PACKAGE).joinpath(filename)
    with ref.open("r", encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    return data


@lru_cache(maxsize=1)
def _intensity_payload() -> dict[str, Any]:
    return _load_json(_INTENSITY_FILE)


@lru_cache(maxsize=1)
def _mix_payload() -> dict[str, Any]:
    return _load_json(_MIX_FILE)


def available_years() -> list[int]:
    """Sorted list of years present in the bundled dataset."""
    return sorted(int(y) for y in _intensity_payload()["intensities"])


def latest_year() -> int:
    return available_years()[-1]


def get_intensity(year: int | None = None) -> GridIntensity:
    """Return intensity for ``year`` (default: latest bundled year).

    Raises :class:`KeyError` with a helpful message if the year is unknown.
    """
    payload = _intensity_payload()
    years = payload["intensities"]
    if year is None:
        year = latest_year()
    key = str(year)
    if key not in years:
        known = ", ".join(str(y) for y in available_years())
        raise KeyError(f"no bundled Pakistan intensity for {year}. Available years: {known}")
    notes = [
        "Ember full-lifecycle estimate (IPCC AR5-based factors), not a measurement",
        "dataset is revised roughly twice monthly; verify current values at "
        + str(payload.get("source_url", "ember-energy.org")),
        "T&D losses (~18%, NEPRA) are excluded; multiply by ~1/(1-loss) if your "
        "reporting boundary requires it, and say so",
    ]
    if year == latest_year():
        notes.append(f"latest bundled year ({year}, retrieved {payload.get('retrieved')})")
    return GridIntensity(
        year=year,
        gco2e_per_kwh=float(years[key]),
        source=f"Ember Yearly Electricity Data (CC BY 4.0), retrieved {payload.get('retrieved')}",
        license=str(payload.get("license", "CC BY 4.0")),
        retrieved=str(payload.get("retrieved", "unknown")),
        note="; ".join(notes),
    )


def get_generation_mix(year: int | None = None) -> dict[str, Any]:
    """Return the bundled generation mix for ``year`` (default: latest, 2025)."""
    payload = _mix_payload()
    years = payload.get("years", {})
    if year is None:
        year = max(int(y) for y in years)
    key = str(year)
    if key not in years:
        known = ", ".join(sorted(years))
        raise KeyError(f"no bundled Pakistan generation mix for {year}. Available years: {known}")
    out: dict[str, Any] = dict(years[key])
    out["year"] = year
    out["source"] = payload.get("attribution")
    out["license"] = payload.get("license")
    out["note"] = payload.get("note")
    return out


def list_intensities() -> list[GridIntensity]:
    return [get_intensity(y) for y in available_years()]
