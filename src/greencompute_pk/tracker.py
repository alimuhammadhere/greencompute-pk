"""Metering session lifecycle: EnergyTracker, context manager, decorator.

Usage::

    from greencompute_pk import EnergyTracker, measure, track_energy

    tracker = EnergyTracker()
    tracker.start()
    train()
    report = tracker.stop()

    with measure() as m:
        train()
    print(m.report.emissions_g)

    @track_energy()
    def train(): ...
"""

from __future__ import annotations

import contextlib
import functools
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

import greencompute_pk
from greencompute_pk.grid.intensity import get_intensity
from greencompute_pk.meters.base import EnergyMeter, MeterError
from greencompute_pk.meters.detect import select_meters

F = TypeVar("F", bound=Callable[..., Any])


@dataclass
class EnergyReport:
    """What one measurement run produced. All numbers carry provenance."""

    tool: str
    version: str
    measured: bool
    backend: str
    cpu_joules: float
    gpu_joules: float
    energy_joules: float
    energy_kwh: float
    duration_seconds: float
    pue: float
    intensity_gco2e_per_kwh: float
    intensity_year: int
    intensity_source: str
    intensity_note: str
    emissions_g: float
    emissions_kg: float
    started_at_utc: str
    uncertainty_notes: list[str] = field(default_factory=list)
    selection_notes: list[str] = field(default_factory=list)


class _MeterBundle:
    """Wraps CPU+GPU meters; tolerates one failing mid-run without losing the other."""

    def __init__(self, cpu: EnergyMeter | None, gpu: EnergyMeter | None, notes: list[str]) -> None:
        self.cpu = cpu
        self.gpu = gpu
        self.notes = list(notes)

    def start(self) -> None:
        for meter in (self.cpu, self.gpu):
            if meter is not None:
                meter.start()

    def stop(self) -> tuple[float, float, list[str], list[str], bool]:
        cpu_j, gpu_j = 0.0, 0.0
        backends: list[str] = []
        notes: list[str] = []
        measured = False
        for meter in (m for m in (self.cpu, self.gpu) if m is not None):
            try:
                reading = meter.stop()
            except MeterError as exc:
                notes.append(f"{meter.name} meter failed mid-run ({exc}); its energy is missing")
                continue
            notes.extend(reading.notes)
            backends.append(reading.backend)
            measured = measured or reading.measured
            if reading.backend == "nvml":
                gpu_j += reading.energy_joules
            else:
                cpu_j += reading.energy_joules
        return cpu_j, gpu_j, backends, notes, measured

    def close(self) -> None:
        for meter in (m for m in (self.cpu, self.gpu) if m is not None):
            with contextlib.suppress(Exception):
                meter.close()


class EnergyTracker:
    """Tracks CPU (+GPU when present) energy and converts it to emissions."""

    def __init__(
        self,
        backend: str = "auto",
        *,
        tdp_watts: float | None = None,
        pue: float = 1.0,
        intensity_gco2e_per_kwh: float | None = None,
        intensity_year: int | None = None,
        sample_interval: float = 0.5,
        gpu: bool = True,
        gpu_index: int | None = None,
        powercap_root: Path | str | None = None,
    ) -> None:
        if pue <= 0:
            raise ValueError("pue must be > 0")
        if intensity_gco2e_per_kwh is not None and intensity_gco2e_per_kwh < 0:
            raise ValueError("intensity_gco2e_per_kwh must be >= 0")
        self.backend = backend
        self.tdp_watts = tdp_watts
        self.pue = float(pue)
        self._intensity_override = intensity_gco2e_per_kwh
        self.intensity_year = intensity_year
        self.sample_interval = sample_interval
        self.gpu = gpu
        self.gpu_index = gpu_index
        self.powercap_root = powercap_root
        self._bundle: _MeterBundle | None = None
        self._start_monotonic: float | None = None
        self._started_at_utc: str | None = None
        self.report: EnergyReport | None = None

    # ------------------------------------------------------------------
    def _resolve_intensity(self) -> tuple[float, int, str, str]:
        if self._intensity_override is not None:
            return (
                float(self._intensity_override),
                self.intensity_year or 0,
                "user-supplied --intensity (unverified by this tool)",
                "value provided by the user; not checked against any source",
            )
        gi = get_intensity(self.intensity_year)
        return gi.gco2e_per_kwh, gi.year, gi.source, gi.note

    def start(self) -> EnergyTracker:
        if self._bundle is not None:
            raise RuntimeError("EnergyTracker.start() called twice")
        selection = select_meters(
            self.backend,
            gpu=self.gpu,
            tdp_watts=self.tdp_watts,
            sample_interval=self.sample_interval,
            powercap_root=self.powercap_root,
            gpu_index=self.gpu_index,
        )
        self._bundle = _MeterBundle(selection.cpu_meter, selection.gpu_meter, selection.notes)
        self._start_monotonic = time.monotonic()
        self._started_at_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._bundle.start()
        return self

    def stop(self) -> EnergyReport:
        if self._bundle is None or self._start_monotonic is None:
            raise RuntimeError("EnergyTracker.stop() called before start()")
        duration = time.monotonic() - self._start_monotonic
        cpu_j, gpu_j, backends, meter_notes, measured = self._bundle.stop()
        self._bundle.close()
        total_j = cpu_j + gpu_j
        energy_kwh = total_j / 3_600_000.0
        intensity, iyear, isource, inote = self._resolve_intensity()
        emissions_g = energy_kwh * intensity * self.pue
        report = EnergyReport(
            tool="greencompute-pk",
            version=greencompute_pk.__version__,
            measured=measured,
            backend="+".join(backends) if backends else "none",
            cpu_joules=cpu_j,
            gpu_joules=gpu_j,
            energy_joules=total_j,
            energy_kwh=energy_kwh,
            duration_seconds=duration,
            pue=self.pue,
            intensity_gco2e_per_kwh=intensity,
            intensity_year=iyear,
            intensity_source=isource,
            intensity_note=inote,
            emissions_g=emissions_g,
            emissions_kg=emissions_g / 1000.0,
            started_at_utc=self._started_at_utc or "",
            uncertainty_notes=meter_notes,
            selection_notes=list(self._bundle.notes),
        )
        self.report = report
        self._bundle = None
        return report

    # context manager protocol
    def __enter__(self) -> EnergyTracker:
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stop()


class measure:
    """Context manager yielding the tracker; ``tracker.report`` set on exit."""

    def __init__(self, **kwargs: Any) -> None:
        self.tracker = EnergyTracker(**kwargs)
        self.report: EnergyReport | None = None

    def __enter__(self) -> EnergyTracker:
        return self.tracker.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.report = self.tracker.stop()


def track_energy(func: F | None = None, **kwargs: Any) -> F | Callable[[F], F]:
    """Decorator: run the function under a tracker; attach ``.last_report``.

    Raises the wrapped function's exception unchanged, but still records the report.
    """

    def decorator(fn: F) -> F:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kw: Any) -> Any:
            tracker = EnergyTracker(**kwargs)
            tracker.start()
            try:
                return fn(*args, **kw)
            finally:
                wrapper.last_report = tracker.stop()  # type: ignore[attr-defined]

        wrapper.last_report = None  # type: ignore[attr-defined]
        return wrapper  # type: ignore[return-value]

    if func is not None:
        if not callable(func):
            raise TypeError(
                "track_energy() takes a function or keyword arguments only; "
                f"got func={func!r}. Use @track_energy(backend=\"estimate\", ...)."
            )
        return decorator(func)
    return decorator
