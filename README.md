# GreenCompute-PK 🌱🇵🇰

[![CI](https://github.com/alimuhammadhere/greencompute-pk/actions/workflows/ci.yml/badge.svg)](https://github.com/alimuhammadhere/greencompute-pk/actions/workflows/ci.yml) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml) [![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE) [![Zero telemetry](https://img.shields.io/badge/telemetry-none-brightgreen)](METHODOLOGY.md)

**An open-source Python library and CLI that measures the energy use and *estimated* carbon
footprint of your code and ML training runs — using Pakistan-specific grid assumptions — and
recommends the cheapest-carbon time window to run heavy jobs.**

> ⚠️ **Every number this tool prints is either `MEASURED` (hardware counters) or `ESTIMATED`
> (a model), and each comes with a source and an uncertainty note. Pakistan has no official
> measured grid emission factor — the bundled carbon data are Ember's modeled estimates
> (CC BY 4.0), and the hourly profile is explicitly a **model**, not measured data.**

Zero cost. Zero telemetry. Zero network calls in the library. Works on Windows, Linux, macOS
with graceful degradation when hardware counters are missing.

## Why this exists

Tools like [CodeCarbon](https://github.com/mlco2/codecarbon) measure compute energy but default
to global/country-average carbon intensity and have no concept of Pakistan's grid mix, its
time-of-day variation, or its load-shedding reality. Students and researchers in Pakistan have
no localized tool — this one computes the *same* energy measurement but multiplies it by
Pakistan's grid intensity, shows you the *hourly* shape of that intensity (clearly labeled as a
model), and finds the lowest-carbon window to run a training job.

## Install

Not on PyPI yet (release workflow is ready; PyPI publish is pending). Install from GitHub:

```bash
pip install "greencompute-pk @ git+https://github.com/alimuhammadhere/greencompute-pk.git"            # core
pip install "greencompute-pk[nvml] @ git+https://github.com/alimuhammadhere/greencompute-pk.git"      # + NVIDIA GPU metering (recommended on your laptop)
```

Or clone and install editable: `git clone https://github.com/alimuhammadhere/greencompute-pk.git && cd greencompute-pk && pip install -e .`

Requires Python 3.10+. No paid anything.

## Quick start (Windows 11 + NVIDIA laptop)

```bash
# 1. Measure any command
gcpk run -- python train.py

# 2. See Pakistan's grid intensity (Ember, CC BY 4.0)
gcpk intensity

# 3. When is the greenest 3-hour window to run my job in the next 24h?
gcpk schedule --duration 3h --deadline 24h --kwh 4.5

# 4. What does this machine support? (paste this into bug reports)
gcpk info
```

Example output:

```
╭──────────── GreenCompute-PK — ESTIMATED (model — not a measurement) ────────────╮
│ Field                      Value                                                │
│ Backend(s)                 rapl unavailable... fell back to estimate            │
│ Energy                     0.012345 kWh  (44.4 J)                               │
│ Grid intensity             308 gCO₂e/kWh (2025)                                 │
│ Estimated emissions        3.80 g CO₂e                                          │
╰────────────────────────────────────────────────────────────────────────────────╯
```

(In CI or on stock Linux the CPU meter falls back to a TDP×utilization estimate — that is
expected and the output says so. On your Windows 11 laptop, RAPL is not exposed, so the CPU
side is estimated while the NVIDIA GPU side uses NVML hardware readings via `nvidia-ml-py`.)

## Library usage

```python
from greencompute_pk import EnergyTracker, measure, track_energy

# context manager
with measure(intensity_year=2025) as tracker:
    train_model()
print(tracker.report.emissions_g, "grams CO₂e (estimated)")

# decorator
@track_energy(tdp_watts=35)          # your CPU's TDP — please set it honestly
def train(): ...
train()
print(train.last_report)

# manual
t = EnergyTracker(tdp_watts=35)
t.start(); work(); report = t.stop()
```

## What "estimated" vs "measured" means here

| Layer | Source | Label |
|-------|--------|-------|
| CPU energy, Linux | RAPL counters (`/sys/class/powercap`) | `measured` (package only) |
| GPU energy (NVIDIA) | NVML cumulative counter or power integration | `measured` |
| CPU energy, Windows/macOS fallback | psutil CPU% × configured TDP | **estimated, ±30–60%** |
| Pakistan grid intensity | Ember Yearly Electricity Data (CC BY 4.0) | **estimated (modeled lifecycle)** |
| Hourly variation | Our documented solar/peak model | **modeled — NOT measured** |

T&D losses (~18%) are excluded from the intensity figure (it is per-kWh-generated); METHODOLOGY.md
explains how to include them and why they are out of scope.

## CLI reference

```
gcpk run [--backend auto|rapl|estimate|nvml] [--tdp-watts W] [--pue 1.0]
         [--intensity-year YYYY] [--no-gpu] [--report terminal|json|csv|none]
         [--output FILE] -- <command>
gcpk schedule --duration 3h --deadline 24h [--kwh 4.5] [--mode flag|avoid]
              [--load-shedding outages.csv] [--top 5] [--json]
gcpk intensity [--year YYYY] [--json]
gcpk info
gcpk version
```

Load-shedding files: CSV `start,end[,label]` or JSON list of `{"start","end","label"}` —
local wall-clock ISO 8601. Example in `examples/loadshedding_example.csv`.

## Scope (v0.1) and non-goals

In scope: energy measurement (decorator/context/CLI), three backends with automatic fallback,
Pakistan grid intensity from bundled versioned data, a clearly-labeled modeled hourly profile,
a sliding-window scheduler with optional outage input, JSON/CSV/terminal reports, tests, CI, docs.

Out of scope: web dashboards, real-time/paid grid APIs, hardware sensors, mobile apps,
per-process GPU attribution, embodied/lifecycle manufacturing emissions of your laptop,
PUE≠1 facility modeling for home users.

## Honesty & data license

- Code: **MIT**.
- Ember data redistributed under **CC BY 4.0** with attribution (see `src/greencompute_pk/grid/data/SOURCES.md`).
- We do **not** redistribute IGES/IFI/NEPRA documents; they are cited for context only.
- No secrets, no personal data, no telemetry. The library performs no network I/O.
- Do not quote the hourly profile as measured. If you have real dispatch data, PRs welcome.

## Development

```bash
git clone https://github.com/alimuhammadhere/greencompute-pk.git && cd greencompute-pk  # or your fork
pip install -e ".[dev]"
pytest --cov
ruff check src tests
mypy
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [METHODOLOGY.md](METHODOLOGY.md), and
[docs/PHASE0_RESEARCH.md](docs/PHASE0_RESEARCH.md) (source audit & assumptions register).

## License

MIT — see [LICENSE](LICENSE). Bundled Ember data: CC BY 4.0 (attribution in SOURCES.md).
