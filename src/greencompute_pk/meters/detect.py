"""Backend auto-detection with explicit, visible fallbacks.

CPU meter policy (``prefer``):

* ``"auto"`` (default): RAPL if it works, else the TDP×utilization estimate.
* ``"rapl"`` / ``"estimate"``: force that backend; fail loudly if unusable.
* ``"nvml"``: no CPU meter; GPU only (for GPU-bound jobs).

GPU: in all policies except ``"nvml"``-CPU-less mode, an NVML GPU meter is
added automatically when NVML and at least one GPU are present. Pass
``gpu=False`` to disable (e.g. CPU-only runs on a GPU machine).

Every decision is returned in ``notes`` so the CLI can show the user exactly
what happened — silent fallback is a known failure mode of this class of tool.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from greencompute_pk.meters.base import EnergyMeter, MeterUnavailable
from greencompute_pk.meters.estimate import DEFAULT_TDP_WATTS, EstimateMeter
from greencompute_pk.meters.nvml import NvmlMeter
from greencompute_pk.meters.rapl import RaplMeter

CPU_POLICIES = ("auto", "rapl", "estimate", "nvml")


@dataclass
class MeterSelection:
    cpu_meter: EnergyMeter | None
    gpu_meter: EnergyMeter | None
    notes: list[str] = field(default_factory=list)


def select_meters(
    prefer: str = "auto",
    *,
    gpu: bool = True,
    tdp_watts: float | None = None,
    sample_interval: float = 0.5,
    powercap_root: Path | str | None = None,
    gpu_index: int | None = None,
) -> MeterSelection:
    """Choose meters for this machine. Never silently downgrades."""
    if prefer not in CPU_POLICIES:
        raise ValueError(f"prefer must be one of {CPU_POLICIES}, got {prefer!r}")

    notes: list[str] = []
    cpu_meter: EnergyMeter | None = None
    tdp = tdp_watts if tdp_watts is not None else DEFAULT_TDP_WATTS

    # ---- CPU side -----------------------------------------------------
    if prefer == "nvml":
        notes.append("CPU meter disabled (--backend=nvml); reporting GPU energy only")
    elif prefer == "estimate":
        cpu_meter = EstimateMeter(tdp_watts=tdp, sample_interval=sample_interval)
        notes.append(f"CPU backend FORCED to estimate (TDP={tdp:g} W) — not a measurement")
    elif prefer == "rapl":
        kwargs = {"powercap_root": powercap_root} if powercap_root is not None else {}
        cpu_meter = RaplMeter(**kwargs)
        cpu_meter._check_available()  # fail loudly now, not mid-measurement
        notes.append("CPU backend FORCED to RAPL")
    else:  # auto
        kwargs = {"powercap_root": powercap_root} if powercap_root is not None else {}
        try:
            rapl = RaplMeter(**kwargs)
            rapl._check_available()
            cpu_meter = rapl
            notes.append("CPU backend: RAPL (hardware counters, CPU package only)")
        except MeterUnavailable as why:
            cpu_meter = EstimateMeter(tdp_watts=tdp, sample_interval=sample_interval)
            notes.append(f"RAPL unavailable ({why}); fell back to ESTIMATE (TDP={tdp:g} W)")

    # ---- GPU side -----------------------------------------------------
    gpu_meter: EnergyMeter | None = None
    if gpu:
        probe = NvmlMeter(device_index=gpu_index, sample_interval=sample_interval)
        try:
            probe._init_nvml()  # throwaway probe; do not reuse state
        except MeterUnavailable as why:
            notes.append(f"GPU meter disabled: {why}")
        else:
            probe.close()
            # Fresh instance: start() initialises its own handles and counters.
            gpu_meter = NvmlMeter(device_index=gpu_index, sample_interval=sample_interval)
            notes.append("GPU backend: NVML (hardware counters/power integration)")

    return MeterSelection(cpu_meter=cpu_meter, gpu_meter=gpu_meter, notes=notes)
