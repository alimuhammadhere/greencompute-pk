"""Compare GreenCompute-PK and CodeCarbon on the same workload.

What this is and is NOT:
  * It is a *sanity check of orders of magnitude*, run under whatever backends
    the machine has. On a machine without RAPL, both tools fall back to
    estimates, so agreement says little about accuracy — it mostly checks that
    we did not make an arithmetic or integration bug.
  * It does NOT publish a "winner". Read benchmarks/README.md.

Requirements:
    pip install greencompute-pk codecarbon

Usage:
    python benchmarks/compare_codecarbon.py [--seconds 3] [--tdp-watts 45]
"""

from __future__ import annotations

import argparse
import json
import time


def workload(seconds: float) -> None:
    """Deterministic-ish CPU burn for the requested wall time."""
    end = time.perf_counter() + seconds
    acc = 0
    while time.perf_counter() < end:
        for i in range(10_000):
            acc += i * i
    if acc == -1:  # keep the optimizer honest
        print(acc)


def run_gcpk(seconds: float, tdp_watts: float) -> dict[str, object]:
    from greencompute_pk import measure

    with measure(backend="auto", tdp_watts=tdp_watts, sample_interval=0.1, gpu=False,
                 intensity_year=2025) as tracker:
        workload(seconds)
    r = tracker.report
    assert r is not None
    return {
        "tool": "greencompute-pk",
        "backend": r.backend,
        "measured": r.measured,
        "energy_wh": r.energy_joules / 3600.0,
        "co2_g": r.emissions_g,
        "intensity_gco2_per_kwh": r.intensity_gco2e_per_kwh,
    }


def run_codecarbon(seconds: float) -> dict[str, object] | None:
    try:
        from codecarbon import EmissionsTracker  # type: ignore[import-not-found]
    except ImportError:
        return None
    # Force the SAME intensity we use (308 gCO2e/kWh) so the comparison is
    # about energy estimation, not about which grid table each tool ships.
    # (No regional PAK lookup is possible offline; this is the honest comparison.)
    tracker = EmissionsTracker(
        measure_power_secs=0.5,
        save_to_file=False,
        log_level="error",
        project_name="greencompute-pk-benchmark",
        force_carbon_intensity_g_co2e_kwh=308.0,
    )
    tracker.start()
    workload(seconds)
    emissions_kg = tracker.stop()
    energy_wh = getattr(tracker, "final_aggr_energy", None)
    return {
        "tool": "codecarbon",
        "measured": "see its log line for the CPU backend (estimate on this host)",
        "energy_wh": energy_wh,
        "co2_g": (emissions_kg or 0.0) * 1000.0,
        "intensity_forced_gco2_per_kwh": 308.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=3.0)
    parser.add_argument("--tdp-watts", type=float, default=45.0)
    args = parser.parse_args()

    gcpk = run_gcpk(args.seconds, args.tdp_watts)
    cc = run_codecarbon(args.seconds)
    print(json.dumps({"workload_seconds": args.seconds, "gcpk": gcpk, "codecarbon": cc},
                     indent=2, default=str))
    if cc is None:
        print("\ncodecarbon is not installed; run: pip install codecarbon", flush=True)


if __name__ == "__main__":
    main()
