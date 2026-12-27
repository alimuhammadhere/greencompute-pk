# Quickstart

## 1. Install

```bash
python -m pip install "greencompute-pk @ git+https://github.com/alimuhammadhere/greencompute-pk.git"        # core (not on PyPI yet)
python -m pip install "greencompute-pk[nvml] @ git+https://github.com/alimuhammadhere/greencompute-pk.git"  # + NVIDIA GPU metering
```

Python 3.10+. Windows, Linux, macOS.

## 2. Measure a run

```bash
gcpk run -- python train.py
```

You will see a table: energy (kWh), estimated emissions (g CO₂e), the backend used,
a `MEASURED`/`ESTIMATED` label, and notes. On stock Linux without RAPL permissions or on
Windows 11, the CPU side is an estimate (psutil × TDP) — set your CPU's TDP honestly:

```bash
gcpk run --tdp-watts 35 -- python train.py
```

## 3. Find the greenest window

```bash
gcpk schedule --duration 3h --deadline 24h --kwh 4.5
```

Output: best start window (local time), its average intensity, expected emissions, the saving
vs starting now, outage warnings (if you pass `--load-shedding file.csv`), and the full
assumption list. **The saving inherits the profile model's error — read the assumptions.**

## 4. Use it in Python

```python
from greencompute_pk import measure

with measure(tdp_watts=35) as tracker:
    train()
print(tracker.report.energy_kwh, "kWh,", tracker.report.emissions_g, "g CO₂e")
```

## 5. Debug your setup

```bash
gcpk info     # platform, bundled data version, meter auto-detection — paste into bug reports
```

## How much do I trust the number?

| Question | Answer |
|---|---|
| CPU joules on Linux with RAPL readable? | Hardware reading; excludes PSU/motherboard |
| CPU joules on Windows 11? | Estimate — TDP×utilization, ±30–60% |
| GPU joules with NVML? | Hardware reading (board power) |
| gCO₂e? | Estimated: Ember lifecycle intensity × energy |
| "Savings" from the scheduler? | Model-internal; real grids vary hourly |

See [Methodology](methodology.md) for the math and [Data & sources](data-sources.md)
for every number's provenance and license.
