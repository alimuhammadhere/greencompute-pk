# Benchmark results — v0.1.0 sandbox run

**Read benchmarks/README.md first. These numbers validate only that nothing is
arithmetically broken and that both tools land in the same ballpark without
hardware counters. They do NOT establish accuracy vs a wall meter.**

## Environment (exact)
- Host: Intel(R) Xeon(R) Processor @ 2.60GHz, 2 cores, Linux 6.1.190+ (container/VM)
- Python 3.13.18, greencompute-pk 0.1.0 (editable install), codecarbon (pip) 2/3.x latest as of 2026-12-26
- **No RAPL**: `/sys/class/powercap` does not exist in this container → both tools estimate
- **No NVIDIA GPU visible**; comparison is CPU-side only
- CodeCarbon forced to `force_carbon_intensity_g_co2e_kwh=308.0` so the comparison is about
  energy estimation, not grid tables
- Workload: pure-Python CPU burn, 2.0 s wall, identical function for both

## Raw outputs (verbatim)

```
{
  "workload_seconds": 2.0,
  "gcpk": {
    "backend": "estimate",
    "measured": false,
    "energy_wh": 0.013458556708298397,
    "co2_g": 0.004145235466155906,
    "intensity_gco2_per_kwh": 308.0
  },
  "codecarbon": {
    "measured": "see its log line for the CPU backend (estimate on this host)",
    "energy_wh": null,
    "co2_g": 0.0020508518289365147,
    "intensity_forced_gco2_per_kwh": 308.0
  }
}
```

## Interpretation (honest)
- CodeCarbon implied energy = 0.00205 g ÷ 308 g/kWh ≈ **6.7 mWh**; GreenCompute-PK reported
  **13.5 mWh** — a factor of ~2. Both ran the same 2 s burn.
- Expected: both are TDP×load models with different utilization weighting and TDP sources.
  Nothing here is a measurement; the workload is also far too short for the sampling
  intervals to average out.
- Known disagreement sources: idle-power floor (ours: 10% TDP floor always; codecarbon:
  different model), utilization sampling method (psutil non-blocking), TDP chosen, sample rates.
- **Conclusion: same order of magnitude, ~2× apart, as expected for estimates. Do not quote
  either number as "the energy" of the workload.**
- Not run: wall-power meter comparison (needs borrowed hardware — protocol in
  benchmarks/README.md §2), NVML path (no GPU in this environment), RAPL path (no powercap).

## How to reproduce
```bash
pip install -e ".[dev]" codecarbon
python benchmarks/compare_codecarbon.py --seconds 2 --tdp-watts 45
```

## TODO (tracked in ROADMAP)
- [ ] Wall-power run on the maintainer's laptop (Windows 11 + NVIDIA) with both tools
- [ ] NVML vs wall-meter delta during GPU burn
- [ ] RAPL vs wall-meter delta on a Linux machine with readable powercap
- [ ] Longer workload (≥5 min) to amortize sampling error
