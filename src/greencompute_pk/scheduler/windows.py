"""Sliding-window lowest-carbon scheduler.

Problem statement
-----------------
Given an hourly intensity function (the bundled modeled profile, or a
user-supplied 24-value file), a job of ``duration`` that must finish by
``end_by``, and optional outage windows: find the contiguous start time
minimising expected emissions.

Algorithm
---------
The intensity curve is piecewise-linear between hourly samples and repeats
daily. For each candidate start time (step ``resolution``), the exact integral
of intensity over ``[start, start+duration)`` is computed by trapezoid over
the segments split at hour boundaries (trapezoid is exact for piecewise-linear
functions). Candidates are sorted by integrated emissions. Because the job's
total energy ``kwh`` is fixed, minimising the intensity integral is equivalent
to minimising total emissions; results also report ``avg_gco2e_per_kwh``.

Complexity
----------
Let H = (end_by − now − duration) / resolution be the number of candidates and
D the job duration in hours. Integration is O(D + 1) per candidate, so the
whole search is O(H × (D + 1)) — with defaults (≤ a week horizon, 30-min steps,
few-hour jobs) this is thousands of trapezoid evaluations: milliseconds.
This is NOT a global dispatch optimiser; it does not co-schedule multiple jobs.

Optimality & honesty
--------------------
The best window is optimal *with respect to the supplied intensity profile*.
Since Pakistan has no public hourly intensity (the bundled profile is a
labelled model), real-world savings will differ. Savings are reported vs
starting now, in the same profile terms.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from greencompute_pk.grid.profile import ModeledProfile
    from greencompute_pk.scheduler.loadshedding import OutageWindow

HOURS_IN_DAY = 24


@dataclass(frozen=True)
class ScheduleCandidate:
    start: datetime
    end: datetime
    avg_intensity_gco2e_per_kwh: float
    emissions_g: float
    saving_vs_now_g: float
    saving_percent: float
    outage_overlaps: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, object]:
        return {
            "start": self.start.isoformat(timespec="minutes"),
            "end": self.end.isoformat(timespec="minutes"),
            "avg_intensity_gco2e_per_kwh": round(self.avg_intensity_gco2e_per_kwh, 2),
            "emissions_g": round(self.emissions_g, 3),
            "saving_vs_now_g": round(self.saving_vs_now_g, 3),
            "saving_percent": round(self.saving_percent, 2),
            "outage_overlaps": list(self.outage_overlaps),
        }


def intensity_at(profile: ModeledProfile, t: datetime) -> float:
    """Piecewise-linear intensity at wall-clock time ``t`` (daily repeat)."""
    hour = t.hour + t.minute / 60.0 + t.second / 3600.0
    h0 = int(hour) % HOURS_IN_DAY
    h1 = (h0 + 1) % HOURS_IN_DAY
    frac = hour - int(hour)
    a = profile.hourly_intensity_gco2e_per_kwh[h0]
    b = profile.hourly_intensity_gco2e_per_kwh[h1]
    return a + (b - a) * frac


def integrate_intensity(profile: ModeledProfile, start: datetime, end: datetime) -> float:
    """Exact integral (gCO2e per kWh)·hours over [start, end), trapezoid per piece."""
    if end <= start:
        raise ValueError("end must be after start")
    points = [start, end]
    t = start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    while t < end:
        points.append(t)
        t += timedelta(hours=1)
    points = sorted(set(points))
    total = 0.0
    for s, e in zip(points, points[1:], strict=False):
        dt_hours = (e - s).total_seconds() / 3600.0
        total += (intensity_at(profile, s) + intensity_at(profile, e)) / 2.0 * dt_hours
    return total


def _validate_inputs(
    duration: timedelta, kwh: float, resolution_minutes: float, mode: str
) -> None:
    if duration <= timedelta(0):
        raise ValueError("duration must be positive")
    if kwh < 0:
        raise ValueError("kwh must be >= 0")
    if resolution_minutes <= 0:
        raise ValueError("resolution_minutes must be > 0")
    if mode not in ("flag", "avoid"):
        raise ValueError("mode must be 'flag' or 'avoid'")


def _emissions_for(
    profile: ModeledProfile, start: datetime, duration: timedelta, kwh: float
) -> tuple[float, float]:
    hours = duration.total_seconds() / 3600.0
    avg = integrate_intensity(profile, start, start + duration) / hours
    return avg, avg * kwh


def _candidate_starts(now: datetime, last_start: datetime, resolution_minutes: float) -> list[datetime]:
    starts: list[datetime] = []
    step = timedelta(minutes=resolution_minutes)
    start = now
    while start < last_start:
        starts.append(start)
        start += step
    starts.append(last_start)
    return starts


def _overlapping(
    outages: list[OutageWindow] | None, start: datetime, end: datetime
) -> list[OutageWindow]:
    if not outages:
        return []
    from greencompute_pk.scheduler.loadshedding import overlapping_outages

    return overlapping_outages(outages, start, end)


def find_windows(
    profile: ModeledProfile,
    *,
    duration: timedelta,
    end_by: datetime,
    now: datetime | None = None,
    kwh: float = 1.0,
    resolution_minutes: float = 30.0,
    outages: list[OutageWindow] | None = None,
    mode: str = "flag",
    top: int = 5,
) -> list[ScheduleCandidate]:
    """Rank candidate start times, best first.

    ``mode='avoid'`` drops windows overlapping ``outages`` entirely;
    ``mode='flag'`` keeps them and lists the overlapping outage labels.
    """
    _validate_inputs(duration, kwh, resolution_minutes, mode)
    now = now or datetime.now()
    end_by = end_by.replace(tzinfo=None)
    now = now.replace(tzinfo=None)
    last_start = end_by - duration
    if last_start < now:
        raise ValueError(
            f"job of duration {duration} cannot finish by {end_by.isoformat()} "
            f"if started now ({now.isoformat()})"
        )

    _, emissions_now = _emissions_for(profile, now, duration, kwh)

    candidates: list[ScheduleCandidate] = []
    for start in _candidate_starts(now, last_start, resolution_minutes):
        overlaps = _overlapping(outages, start, start + duration)
        if mode == "avoid" and overlaps:
            continue
        avg, emissions = _emissions_for(profile, start, duration, kwh)
        saving = emissions_now - emissions
        saving_pct = (saving / emissions_now * 100.0) if emissions_now > 0 else 0.0
        candidates.append(
            ScheduleCandidate(
                start=start,
                end=start + duration,
                avg_intensity_gco2e_per_kwh=avg,
                emissions_g=emissions,
                saving_vs_now_g=saving,
                saving_percent=saving_pct,
                outage_overlaps=tuple(
                    o.label or f"{o.start.isoformat(timespec='minutes')}→{o.end.isoformat(timespec='minutes')}"
                    for o in overlaps
                ),
            )
        )

    candidates.sort(key=lambda c: c.emissions_g)
    return candidates[:top]
