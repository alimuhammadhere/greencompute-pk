"""Fallback estimate: CPU utilization (psutil) x configurable TDP.

This is **not a measurement**. It exists so the tool works on any machine
(macOS, stock Windows, CI runners) where RAPL is unavailable.

Model (documented in METHODOLOGY.md)::

    P(t) = TDP x (idle_fraction + (1 - idle_fraction) x util(t))

where ``util(t)`` is ``psutil.cpu_percent`` as a fraction. Energy is the
rectangle-rule integral of sampled power. The defaults are placeholders, not
hardware data:

* ``tdp_watts`` default 45 W is an arbitrary laptop-class placeholder — set
  your CPU's real TDP (or PL1) for meaningful numbers.
* Expect roughly **±30–60 %** error vs a wall meter; worse for bursty loads.
"""

from __future__ import annotations

import threading
import time

import psutil

from greencompute_pk.meters.base import EnergyMeter, MeterError, MeterReading

DEFAULT_TDP_WATTS = 45.0
DEFAULT_IDLE_FRACTION = 0.1


class EstimateMeter(EnergyMeter):
    """Estimates CPU energy from utilization and a configurable TDP."""

    name = "estimate"
    measured = False

    def __init__(
        self,
        tdp_watts: float = DEFAULT_TDP_WATTS,
        idle_fraction: float = DEFAULT_IDLE_FRACTION,
        sample_interval: float = 0.5,
    ) -> None:
        if tdp_watts <= 0:
            raise ValueError("tdp_watts must be > 0")
        if not 0.0 <= idle_fraction <= 1.0:
            raise ValueError("idle_fraction must be in [0, 1]")
        if sample_interval <= 0:
            raise ValueError("sample_interval must be > 0 seconds")
        self.tdp_watts = float(tdp_watts)
        self.idle_fraction = float(idle_fraction)
        self.sample_interval = float(sample_interval)
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._energy_joules = 0.0
        self._last_t: float | None = None
        self._last_p: float | None = None
        self._samples = 0

    def _power_watts(self) -> float:
        util = psutil.cpu_percent(interval=None) / 100.0
        util = min(1.0, max(0.0, util))
        return self.tdp_watts * (self.idle_fraction + (1.0 - self.idle_fraction) * util)

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            now = time.monotonic()
            p = self._power_watts()
            if self._last_t is not None and self._last_p is not None:
                dt = now - self._last_t
                if dt > 0:
                    self._energy_joules += self._last_p * dt
                    self._samples += 1
            self._last_t, self._last_p = now, p
            self._stop_event.wait(self.sample_interval)

    def start(self) -> None:
        psutil.cpu_percent(interval=None)  # prime; first call returns meaningless 0.0
        self._energy_joules = 0.0
        self._last_t = None
        self._last_p = None
        self._samples = 0
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, name="gcpk-estimate", daemon=True)
        self._thread.start()

    def stop(self) -> MeterReading:
        if self._thread is None:
            raise MeterError("EstimateMeter.stop() called before start()")
        self._stop_event.set()
        self._thread.join(timeout=2.0)
        if self._last_t is not None and self._last_p is not None:
            now = time.monotonic()
            dt = now - self._last_t
            if dt > 0:
                self._energy_joules += self._last_p * dt
                self._samples += 1
        notes = (
            f"ESTIMATE (not measured): psutil.cpu_percent × TDP={self.tdp_watts:g} W "
            f"(idle_fraction={self.idle_fraction:g}), {self._samples + 1} samples at "
            f"≈{self.sample_interval:g}s; typical error ±30–60% vs wall power",
            "TDP is a config value, not a hardware reading — set --tdp-watts to your CPU's "
            "actual TDP/PL1 for a less wrong estimate",
        )
        self._thread = None
        return MeterReading(
            energy_joules=self._energy_joules,
            backend=self.name,
            measured=False,
            source="Estimate: psutil CPU utilization × configured TDP",
            notes=notes,
        )

    def close(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._stop_event.set()
            self._thread.join(timeout=2.0)
            self._thread = None
