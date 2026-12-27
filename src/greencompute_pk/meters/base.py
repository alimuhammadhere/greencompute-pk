"""Abstract meter interface.

A *meter* measures the electrical energy consumed by this machine (or an
estimate of it) between :meth:`EnergyMeter.start` and :meth:`EnergyMeter.stop`.

Hard rules for all meters (project constraint: nothing may be presented as
measured when it is not):

* ``measured`` is ``True`` only for direct hardware counters (RAPL, NVML).
* Every reading carries a ``source`` string and ``notes`` with an uncertainty
  statement and a verification path.
* Meters never print or log directly; callers surface notes to the user.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class MeterError(RuntimeError):
    """A meter failed while running (e.g. counter went backwards)."""


class MeterUnavailable(MeterError):
    """The requested meter cannot be used on this machine/configuration.

    Detection code catches this to fall back to the next backend, and CLI
    reports it to the user instead of swallowing it silently.
    """


@dataclass(frozen=True)
class MeterReading:
    """Result of one measurement interval."""

    energy_joules: float
    backend: str
    measured: bool
    source: str
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def energy_kwh(self) -> float:
        return self.energy_joules / 3_600_000.0


class EnergyMeter(ABC):
    """Interface for CPU/GPU energy meters. Implementations are not thread-safe."""

    #: Short machine-readable name, e.g. ``"rapl"``, ``"nvml"``, ``"estimate"``.
    name: str = "abstract"
    #: True if this backend reads hardware counters rather than modelling.
    measured: bool = False

    @abstractmethod
    def start(self) -> None:
        """Prime internal state and (for sampling meters) start sampling."""

    @abstractmethod
    def stop(self) -> MeterReading:
        """Finish the interval and return the energy consumed."""

    def close(self) -> None:  # pragma: no cover - default no-op
        """Release any resources; safe to call after :meth:`stop`."""
