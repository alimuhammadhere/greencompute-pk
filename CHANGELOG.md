# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); this project adheres to SemVer.

## [0.1.0] - 2026-12-26

First public alpha. Everything is experimental; numbers are estimates unless labeled MEASURED.

### Added
- `EnergyTracker` (context manager), `measure()`, `@track_energy` decorator.
- Backends: Linux RAPL (package domains, wraparound-safe), NVIDIA NVML (cumulative
  counter or power integration), and a psutil×TDP estimate fallback — all with automatic,
  *visible* fallback and per-backend honesty notes.
- `gcpk run` CLI wrapper for any command; exit code propagates.
- Bundled Pakistan grid intensity 2000–2025 (Ember Yearly Electricity Data, CC BY 4.0,
  full source/license/verification notes in `grid/data/SOURCES.md`).
- Modeled hourly intensity profile (solar bell + evening peak, normalized to annual mean) —
  explicitly labeled MODELED, tunable via `grid/data/profile_modeled.json`.
- `gcpk schedule`: sliding-window lowest-carbon start recommendation with optional
  load-shedding avoid/flag input (CSV/JSON) and outage-overlap reporting.
- `gcpk intensity`, `gcpk info`, `gcpk version`.
- Reports: JSON, CSV, Rich terminal; intensity provenance always attached.
- Tests (unit + property-based for scheduler), CI matrix (Linux/Windows/macOS × Python 3.10–3.13),
  ruff + strict mypy, METHODOLOGY.md, MkDocs skeleton, benchmarking methodology vs CodeCarbon.

### Known limitations
- No measured hourly Pakistan grid data exists publicly; the hourly profile is a model.
- RAPL is quantified CPU-package energy only; excludes PSU, motherboard, RAM, display.
- The estimate fallback can err ±30–60%.
- Windows RAPL-equivalent (Energy Meter Interface) is not implemented in v0.1 (see ROADMAP).
