# Methodology

The full, maintained methodology lives in **METHODOLOGY.md** at the repository root — it is
long by design. Condensed version:

## Energy

| Backend | Platform | Type |
|---|---|---|
| RAPL powercap `energy_uj` (package domains) | Linux | MEASURED |
| NVML cumulative counter or 0.5s power integration | NVIDIA GPUs | MEASURED |
| `psutil.cpu_percent × TDP` (`P = TDP·(0.1 + 0.9·util)`) | everywhere | ESTIMATED (±30–60%) |

## Carbon

`emissions_g = energy_kwh × intensity × PUE` with PUE=1 default (laptop). Ember full-lifecycle
gCO₂e intensity; T&D losses (~18.3%) excluded by default (Scop-3); to include: divide by
(1 − 0.1831) and say so.

## Hourly profile

`MODELED — NOT MEASURED.` `multiplier[h] = (1 − 0.45·solar(h) + 0.15·peak(h)) / mean(raw)`,
anchored so the daily mean equals Ember's annual intensity (308 g/kWh for 2025). Noon ≈ 189,
20:00 ≈ 395 g/kWh. Tunable; replaceable with real dispatch data.

## Scheduler

Piecewise-linear intensity; trapezoid integration (exact per segment); candidates every 30 min;
O(H×(D+1)); load-shedding via user CSV/JSON (`flag` or `avoid` modes). Optimal w.r.t. the
supplied profile only — never w.r.t. an unknowable real grid.

## Limitations (the short list)

Straight answer: estimates can err ±30–60% even RAPL (no PSU losses); profile is a model; sub-second jobs
measure in milligrams; not for regulatory assurance. Read METHODOLOGY.md §9 before citing.
