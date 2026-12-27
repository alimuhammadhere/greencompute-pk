"""NVIDIA GPU meter via NVML (optional dependency ``greencompute-pk[nvml]``).

Two modes, chosen automatically:

1. **Counter mode** — if the driver exposes ``nvmlDeviceGetTotalEnergyConsumption``
   (millijoules, a cumulative counter), energy is the counter delta. No sampling.
2. **Sampling mode** — otherwise, a background thread polls
   ``nvmlDeviceGetPowerUsage`` (milliwatts) every ``sample_interval`` seconds and
   integrates with the rectangle rule. Fine for ≥0.2 s intervals; accuracy
   depends on how steady the load is between samples.

Notes and honest limits:

* NVML energy is **host-wide GPU power** — on a laptop there is only one owner
  of the GPU, so this is the right scope for this tool.
* NVML reports board power for many GeForce cards (not pure chip power).
* NVML does not attribute energy per process.
* Import of ``pynvml`` is lazy so the package imports fine without it.
"""

from __future__ import annotations

import contextlib
import threading
import time
from types import ModuleType
from typing import cast

from greencompute_pk.meters.base import EnergyMeter, MeterError, MeterReading, MeterUnavailable


def _import_pynvml() -> ModuleType:
    try:
        import pynvml
    except ImportError as exc:
        raise MeterUnavailable(
            "nvidia-ml-py is not installed. Install it with: pip install greencompute-pk[nvml]"
        ) from exc
    return cast(ModuleType, pynvml)


class NvmlMeter(EnergyMeter):
    """Measures energy of one or all NVIDIA GPUs via NVML."""

    name = "nvml"
    measured = True

    def __init__(self, device_index: int | None = None, sample_interval: float = 0.5) -> None:
        if sample_interval <= 0:
            raise ValueError("sample_interval must be > 0 seconds")
        self.device_index = device_index
        self.sample_interval = float(sample_interval)
        self._nvml: ModuleType | None = None
        self._handles: list[object] = []
        self._counter_mode = False
        self._start_mj: dict[int, float] = {}
        self._integrate_joules = 0.0
        self._last_sample_t: float | None = None
        self._last_sample_w: list[float] = []
        self._stop_event = threading.Event()
        self._sampler: threading.Thread | None = None

    # -- setup ----------------------------------------------------------
    def _init_nvml(self) -> None:
        nvml = _import_pynvml()
        try:
            nvml.nvmlInit()
            count = int(nvml.nvmlDeviceGetCount())
        except Exception as exc:  # driver missing / NVML error
            raise MeterUnavailable(f"NVML initialisation failed: {exc}") from exc
        if count < 1:
            raise MeterUnavailable("NVML reports no NVIDIA GPUs on this machine")
        indices = list(range(count)) if self.device_index is None else [self.device_index]
        for idx in indices:
            if idx >= count:
                raise MeterUnavailable(f"GPU index {idx} requested but only {count} GPU(s) present")
            try:
                handle = nvml.nvmlDeviceGetHandleByIndex(idx)
            except Exception as exc:
                raise MeterUnavailable(f"cannot open GPU {idx}: {exc}") from exc
            self._handles.append(handle)
        self._nvml = nvml
        self._counter_mode = hasattr(nvml, "nvmlDeviceGetTotalEnergyConsumption") and all(
            self._try_read_total_energy_mj(h) is not None for h in self._handles
        )

    def _try_read_total_energy_mj(self, handle: object) -> float | None:
        assert self._nvml is not None
        try:
            value = self._nvml.nvmlDeviceGetTotalEnergyConsumption(handle)
        except Exception:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _power_watts(self, handle: object) -> float:
        assert self._nvml is not None
        milliwatts = self._nvml.nvmlDeviceGetPowerUsage(handle)
        return float(milliwatts) / 1000.0

    # -- sampling mode ----------------------------------------------------
    def _sample_loop(self) -> None:
        while not self._stop_event.is_set():
            now = time.monotonic()
            if self._last_sample_t is not None:
                dt = now - self._last_sample_t
                if dt > 0:
                    self._integrate_joules += sum(self._last_sample_w) * dt
            try:
                powers = [self._power_watts(h) for h in self._handles]
            except Exception:
                powers = self._last_sample_w  # keep last good sample, note it via count later
            self._last_sample_w = powers
            self._last_sample_t = now
            self._stop_event.wait(self.sample_interval)

    # -- interface --------------------------------------------------------
    def start(self) -> None:
        self._init_nvml()
        self._integrate_joules = 0.0
        self._last_sample_t = None
        self._last_sample_w = []
        self._start_mj = {}
        if self._counter_mode:
            for i, h in enumerate(self._handles):
                mj = self._try_read_total_energy_mj(h)
                assert mj is not None  # checked in _init_nvml
                self._start_mj[i] = mj
        else:
            self._stop_event.clear()
            self._sampler = threading.Thread(target=self._sample_loop, name="gcpk-nvml", daemon=True)
            self._sampler.start()

    def stop(self) -> MeterReading:
        if self._nvml is None:
            raise MeterError("NvmlMeter.stop() called before start()")
        notes: list[str] = []
        if self._counter_mode:
            total_mj = 0.0
            for i, h in enumerate(self._handles):
                mj = self._try_read_total_energy_mj(h)
                if mj is None:
                    raise MeterError("NVML energy counter disappeared mid-run")
                delta = mj - self._start_mj[i]
                if delta < 0:  # counter wrapped (wraps at ~2^64 mJ, but be safe)
                    delta = mj  # treat run as entirely within the current epoch
                    notes.append("NVML counter appears to have wrapped; energy may be underestimated")
                total_mj += delta
            joules = total_mj / 1000.0
            notes.append("NVML cumulative energy counter (board power), not per-process")
        else:
            self._stop_event.set()
            if self._sampler is not None:
                self._sampler.join(timeout=2.0)
            if self._last_sample_t is not None:
                now = time.monotonic()
                dt = now - self._last_sample_t
                if dt > 0:
                    self._integrate_joules += sum(self._last_sample_w) * dt
            joules = self._integrate_joules
            notes.append(
                f"GPU power integrated from {self.sample_interval:.2f}s samples "
                "(rectangle rule); short bursts between samples may be missed"
            )
            notes.append("NVML reports board power, not chip-only power")
        notes.append("GPU energy is host-wide; on a shared GPU it includes other processes")
        with contextlib.suppress(Exception):
            self._nvml.nvmlShutdown()
        self._nvml = None
        self._handles = []
        return MeterReading(
            energy_joules=joules,
            backend=self.name,
            measured=True,
            source="NVIDIA NVML via pynvml (nvmlDeviceGetTotalEnergyConsumption / PowerUsage)",
            notes=tuple(notes),
        )

    def close(self) -> None:
        if self._sampler is not None and self._sampler.is_alive():
            self._stop_event.set()
            self._sampler.join(timeout=2.0)
        if self._nvml is not None:
            with contextlib.suppress(Exception):
                self._nvml.nvmlShutdown()
            self._nvml = None
