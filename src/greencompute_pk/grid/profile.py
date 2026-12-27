"""MODELED hourly intensity profile for Pakistan — never presented as measured.

There is no public hourly carbon-intensity dataset for Pakistan. This module
implements the transparent, tunable model documented in METHODOLOGY.md §5:

    raw[h]        = 1 - solar_strength * solar_shape[h] + peak_strength * peak_shape[h]
    multipliers   = raw / mean(raw)          # daily mean multiplier == 1
    intensity[h]  = annual_intensity * multipliers[h]

Hours are wall-clock hours 0–23 (local time). The model repeats daily; v0.1
does not model seasonality. All magnitudes are engineering judgement and are
labeled as such everywhere they appear.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any

from greencompute_pk.grid.intensity import get_intensity

_DATA_PACKAGE = "greencompute_pk.grid.data"
_PROFILE_FILE = "profile_modeled.json"
HOURS_IN_DAY = 24


@dataclass(frozen=True)
class ModeledProfile:
    """A 24-value hourly intensity series derived from the model."""

    base_year: int
    annual_intensity_gco2e_per_kwh: float
    hourly_intensity_gco2e_per_kwh: tuple[float, ...]  # length 24
    multipliers: tuple[float, ...]  # length 24, arithmetic mean == 1
    data_type: str
    notes: tuple[str, ...]

    def intensity_at_hour(self, hour: int) -> float:
        if not 0 <= hour <= 23:
            raise ValueError(f"hour must be in [0, 23], got {hour}")
        return self.hourly_intensity_gco2e_per_kwh[hour]


def compute_multipliers(
    solar_shape: list[float],
    peak_shape: list[float],
    solar_strength: float,
    peak_strength: float,
) -> list[float]:
    """Deterministic model; kept separate so tests can verify the JSON matches."""
    if len(solar_shape) != HOURS_IN_DAY or len(peak_shape) != HOURS_IN_DAY:
        raise ValueError("solar_shape and peak_shape must have 24 entries")
    raw = [
        1.0 - solar_strength * s + peak_strength * p
        for s, p in zip(solar_shape, peak_shape, strict=True)
    ]
    mean_raw = sum(raw) / HOURS_IN_DAY
    if mean_raw <= 0:
        raise ValueError("degenerate model parameters (mean <= 0)")
    return [r / mean_raw for r in raw]


@lru_cache(maxsize=1)
def _profile_payload() -> dict[str, Any]:
    ref = resources.files(_DATA_PACKAGE).joinpath(_PROFILE_FILE)
    with ref.open("r", encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    return data


def modeled_profile(year: int | None = None) -> ModeledProfile:
    """Return the bundled modeled profile for ``year`` (default: latest).

    The annual anchor comes from the Ember intensity for that year; the hourly
    shape comes from the bundled model parameters.
    """
    payload = _profile_payload()
    model = payload["model"]
    annual = get_intensity(year).gco2e_per_kwh
    multipliers = tuple(compute_multipliers(
        list(model["solar_shape"]),
        list(model["peak_shape"]),
        float(model["solar_strength"]),
        float(model["peak_strength"]),
    ))
    hourly = tuple(annual * m for m in multipliers)
    return ModeledProfile(
        base_year=year or int(payload["base_year"]),
        annual_intensity_gco2e_per_kwh=annual,
        hourly_intensity_gco2e_per_kwh=hourly,
        multipliers=multipliers,
        data_type=str(payload["data_type"]),
        notes=tuple(model.get("assumptions", [])),
    )


def load_profile_file(path: str | Path) -> ModeledProfile:
    """Load a user-supplied profile JSON (same schema as the bundled file).

    Users with real measured data (e.g. from their DISCO/NTDC) can drop it in
    here and get every downstream feature for free. The file must contain
    ``hourly_intensity_gco2e_per_kwh`` with 24 numbers.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    hourly = data.get("hourly_intensity_gco2e_per_kwh")
    if not isinstance(hourly, list) or len(hourly) != HOURS_IN_DAY:
        raise ValueError("profile file must define 'hourly_intensity_gco2e_per_kwh': 24 numbers")
    values = [float(v) for v in hourly]
    if any(v < 0 for v in values):
        raise ValueError("intensity values must be non-negative")
    mean = sum(values) / HOURS_IN_DAY
    multipliers = tuple(v / mean for v in values) if mean > 0 else tuple(1.0 for _ in values)
    return ModeledProfile(
        base_year=int(data.get("base_year", 0)),
        annual_intensity_gco2e_per_kwh=mean,
        hourly_intensity_gco2e_per_kwh=tuple(values),
        multipliers=multipliers,
        data_type=str(data.get("data_type", "USER-SUPPLIED PROFILE — provenance unknown")),
        notes=tuple(data.get("model", {}).get("assumptions", ())),
    )
