# METHODOLOGY — GreenCompute-PK v0.1.0

Everything this tool reports is either a **measurement** (hardware counters, labeled
`MEASURED`) or an **estimate** (models, labeled `ESTIMATED`). Pakistan has no official measured
grid emission factor; the bundled grid data are Ember's *modeled* estimates and the time-of-day
profile is ours, explicitly labeled `MODELED PROFILE — NOT MEASURED DATA`. If this file and the
code ever disagree, the code is wrong.

---

## 1. Scope and definitions

Measures: CPU (+ NVIDIA GPU) energy consumed **while your code runs**, converted to estimated
emissions using Pakistan's grid intensity. Not measured: PSU/motherboard/RAM/fans/display
(except via NVML board-power on the GPU), embodied manufacturing emissions, non-grid energy,
other processes on a shared machine (RAPL/NVML are host-wide), your own rooftop solar offset.

Terms: **gCO₂e** = grams CO₂-equivalent, all GHGs, GWP-100. **kWh** = 3.6 × 10⁶ J.
"Intensity" always means gCO₂e per kWh *generated* unless explicitly marked otherwise.

## 2. Energy measurement

### 2.1 RAPL (Linux only, CPU) — `measured`
Reads package-domain energy counters at `/sys/class/powercap/intel-rapl/intel-rapl:*/energy_uj`
(present for AMD since kernel 5.8; same sysfs name). Only `intel-rapl:<n>` package domains are
read — `intel-rapl:<n>:<m>` core/uncore/DRAM sub-domains are deliberately ignored to avoid
double counting. Counter wrap is handled with `max_energy_range_uj` via modular arithmetic; a
backwards counter with no known range raises an error instead of emitting a wrong number.

**What RAPL cannot see:** PSU losses (typically 10–20% on a laptop adapter), motherboard, RAM,
disks, display, fans. RAPL is package silicon energy, not wall energy. Files are root-only on
stock distros since the 2020 side-channel mitigations (`sudo chmod -R a+r /sys/class/powercap/*`
or a udev rule fixes it — never run the tracker as root just for this). Most containers and VMs
do not expose powercap at all; the tool detects this (probe + readable check) and falls back,
**and says so in the output** — CodeCarbon historically hid this behind one log line; we surface it.

### 2.2 NVML (NVIDIA GPUs) — `measured`
Optional dependency `greencompute-pk[nvml]` (`nvidia-ml-py`, BSD license). Modes:

1. **Cumulative counter** — if `nvmlDeviceGetTotalEnergyConsumption` (millijoules) is available,
   energy = counter delta. No sampling error.
2. **Power integration** — otherwise, samples `nvmlDeviceGetPowerUsage` (mW → W) every
   `sample_interval` (default 0.5 s) and integrates with the rectangle rule. Short bursts between
   samples are missed; this is stated in the report notes.

NVML board power on many GeForce cards is board power, not chip-only. It is host-wide, not
per-process. Without NVML the GPU is **not counted at all** — we never invent a GPU estimate.

### 2.3 Estimate fallback — `estimated`
`P(t) = TDP × (idle_fraction + (1 − idle_fraction) × util(t))`, `util` from
`psutil.cpu_percent`, energy = rectangle-rule integral. Defaults: `TDP = 45 W` (arbitrary,
**set yours**), `idle_fraction = 0.1`. Expect **±30–60%** error vs wall; worse for bursty code.
This is the only backend available on stock Windows 11 and macOS in v0.1.

**Windows 11 note:** Windows 11 exposes the same RAPL counters via the *Energy Meter Interface*
(EMI) — no admin rights, no driver (CodeCarbon uses it). We do **not** ship an EMI backend in
v0.1 because we cannot test it here and refuse to ship untested native code; it is the v0.2
priority (see ROADMAP.md). On macOS, Apple `powermetrics` needs sudo; same decision — not shipped.

### 2.4 Fallback order (CPU)
`auto`: RAPL → estimate. Forced policies (`rapl`, `estimate`) fail loudly rather than silently
do something else. GPU is auto-added whenever NVML works; `--no-gpu` disables.

## 3. From joules to emissions

```
energy_kwh        = energy_joules / 3_600_000
emissions_gCO2e   = energy_kwh × intensity_gCO2e/kWh × PUE
```

PUE multiplies *facility* energy (cooling, power distribution); for a laptop on a desk PUE = 1.0
and we say datacenters should pass their actual PUE (`--pue`). Worked example: 0.5 J over 2 s…
(i.e.) a 0.01 Wh estimate at 308 g/kWh → 0.010 Wh × 308 g/kWh ÷ 1000 Wh/kWh = **3.08 mg CO₂e**
(yes, milligrams — laptop workloads are tiny; the tool prints 6 decimals).

## 4. Pakistan's grid intensity — data and provenance

**Primary source: Ember, *Yearly Electricity Data* (CC BY 4.0), retrieved 2026-12-26.**
CC BY 4.0 permits redistribution; attribution is embedded in every data file and every report,
and `grid/data/SOURCES.md` ships inside the wheel. Ember's figure is a **full life-cycle**
intensity (IPCC AR5-based technology factors, all GHGs GWP-100), not combustion-only — do not
mix it with direct-combustion factors (DEFRA-style direct Scope 2 numbers will be lower).

Bundled values (gCO₂e/kWh, net generation): 2015: 432 · 2016: 457 · 2017: 486 · 2018: 485 ·
2019: 469 · 2020: 464 · 2021: 453 · 2022: 401 · 2023: 365 · 2024: **334** · 2025: **308**.

2025 mix (Ember): hydro 23.1% · gas 23.0% · solar 21.4% (net-metered rooftop dominates) ·
coal 14.5% · nuclear 14.0% · wind 2.2% · other fossil 1.5% · bioenergy 0.4% · generation ≈171 TWh ·
power-sector emissions ≈52.7 MtCO₂. 2024: 334 g, mix gas 28.0/hydro 25.4/nuclear 15.3/coal 13.4/
solar 13.1.

**What this is not:**
- Not a measurement. Ember compiles national sources (NEPRA/NTDC reporting, IEA, etc.) and models revisions ~twice monthly; values drift by ~1 gCO₂e/kWh
  between refreshes. Mirrors disagree on 2025 (308 vs 309). We ship 308 and disclose this.
- Not inclusive of T&D losses. Ember is per-kWh-*generated*; Pakistan's T&D losses were ~18.31%
  in FY2023-24 (allowed 11.77%) per NEPRA. If your reporting boundary is *consumption*, divide
  intensity by (1 − 0.1831) ≈ ×1.224 and state that you did. We do not do this silently.
- Not comparable to IGES/IFI **combined margin** factors (Pakistan ≈ 0.547 / 0.453 tCO₂/MWh in
  v11.4-era and IFI v2.0 tables — **verify in the current files**). Margins answer "what would a
  *new* renewable project displace", not "what is the average electron worth"; GHG Protocol Scope 2
  forbids margins for location-based accounting. IGCEP's 0.278 kgCO₂/kWh (FY2024-25 base case) is a
  **planning projection**, not a measurement.
- FY vs CY: AHL reports FY24 = 127.2 TWh; PACRA/Renewables First cite ~137.2 TWh; Ember's CY2024 ≈
  151 TWh. Scope differences (NTDC-only vs national incl. K-Electric) and fiscal vs calendar year.
  We use Ember consistently and never blend sources inside one calculation.

Selection rationale: Ember is the only free, redistributable, attribution-clean, full-lifecycle
series with annual Pakistan coverage. If you have a better source, the loader accepts any yearly
JSON in the same schema — replace, don't patch.

## 5. The modeled hourly profile — `MODELED PROFILE, NOT MEASURED DATA`

**There is no public hourly carbon-intensity dataset for Pakistan.** Anything selling one for
free is invented. We therefore ship a transparent model in `grid/data/profile_modeled.json`:

```
raw[h]        = 1 − solar_strength × solar_shape[h] + peak_strength × peak_shape[h]
multipliers   = raw / mean(raw)                  # 24h arithmetic mean of multipliers == 1
intensity[h]  = annual_intensity_ember × multipliers[h]
```

Parameters (all tunable in the JSON): `solar_strength=0.45` (bell 07:00–17:00, peak 12:00–13:00,
shape 0.08/0.35/0.62/0.80/0.93/1.00/0.96/0.82/0.62/0.38/0.12), `peak_strength=0.15` (residential
evening peak 18:00–22:00 bump 0.5/0.8/1.0/0.8/0.4), anchored to the Ember annual value
(2025: 308 g/kWh → 188.9 g/kWh at noon, 395.0 g/kWh at 20:00).

Why this shape: Pakistan's net-metered solar adds zero-marginal-carbon energy midday; the
18:00–22:00 residential peak is met disproportionately by RLNG/gas and peaking plants;
overnight dispatch is gas/nuclear/coal/hydro without solar offset, hence above the annual mean.

**Confidence:** the *shape* (cheaper at noon, costlier in the evening) is robust and matches how
every dispatch-limited, solar-heavy grid behaves; the *absolute values are engineering judgement*.
The profile preserves the annual energy-weighted average exactly by construction. It models no
seasonality (hydro monsoon vs winter gas constraints), no DISCO-level differences, no net-metering
for a specific user. Replace with measured dispatch data when Pakistan publishes it — the loader
takes any 24-value JSON; the scheduler will use it unchanged.

## 6. Scheduler — sliding-window minimization

Problem: pick the contiguous start time minimizing expected emissions for a job of fixed
duration `D` that must finish by `end_by`, given the (modeled) hourly intensity curve and
optional outage windows.

Method: intensity is piecewise-linear between hourly samples (repeats daily). For each candidate
start (default step 30 min), the exact integral over `[t, t+D)` is computed by splitting at hour
boundaries and applying the trapezoid rule (exact for piecewise-linear functions). Emissions =
`kwh × ∫ intensity dt / D`. Candidates are sorted; the best is optimal **with respect to the
supplied profile** — not with respect to reality, which we do not observe.

Complexity: `H = (end_by − now − D)/Δ` candidates, each integration costs O(D_hours + 1) ⇒
**O(H × (D+1))** — thousands of trapezoid evaluations for typical inputs; milliseconds.
Memory O(top). Not a multi-job co-scheduler; no price signal; no seasonal model; ties broken by
earlier start.

Load-shedding: user-supplied CSV (`start,end,label`) or JSON (`[{"start","end","label"}]`),
interpreted as local wall-clock (tz stripped — we never guess your DISCO's timezone).
`--mode flag` annotates overlapping windows; `--mode avoid` removes them from the ranking
(exit code 3 if nothing feasible remains).

## 7. Validation & benchmarks

See `benchmarks/` (methodology, protocol, RESULTS.md). Summary of the 2026-12-26 sandbox run:
no RAPL, no GPU; GreenCompute-PK estimate 13.5 mWh vs CodeCarbon-implied 6.7 mWh for the same
2 s CPU burn — ~2× apart, same order of magnitude, **neither is a wall-power measurement**.
Wall-meter validation on the maintainer's laptop is pending (protocol documented).

## 8. Assumptions register (mirror of docs/PHASE0_RESEARCH.md §3, A1–A14)

A1 Ember = default intensity · A2 hourly = labeled model · A3 solar/peak shape rationale ·
A4 grid-average for users' supply · A5 host-wide counters · A6 TDP×util estimate ±30–60% ·
A7 PUE=1 default · A8 lifecycle CO₂e accounting · A9 imports (~1%) ignored · A10 no network,
no telemetry · A11 pynvml optional, lazy · A12 MIT + CC BY 4.0 · A13 EMI deferred (untested) ·
A14 no DISCO/seasonal modeling in v0.1.

## 9. Honest limitations (read this before citing us in a paper)

1. Absolute emissions figures are uncertain to ±30–60% even with RAPL (excludes PSU losses),
   and the CPU estimate alone can err ±50%. The RAPL/NVML *relative* comparison between two runs
   on the same machine is much more trustworthy than the absolute value.
2. The hourly profile is a model; scheduler "savings" inherit that model's error, including sign
   error on unusual days (e.g., extended hydro dispatch during heatwaves, NTDC emergencies).
3. Grid data are with full lifecycle scope and exclude T&D losses — state your boundary when reporting.
4. Small jobs measure as *milligrams*; treat sub-second measurements as noise.
5. Not audited for KE Scope 2 assurance; do not use for regulatory reporting without a qualified
   reviewer. It is an educational and awareness tool with honest error bars.

## 10. Reproducing the numbers

Data files are versioned (`data_version`, `retrieved`). Tests pin the Ember spot values (2023: 365,
2024: 334, 2025: 308) and the profile's normalization (mean multiplier = 1). CI runs Linux/Windows/macOS
× Python 3.10–3.13. To refresh data: edit JSON → bump `data_version` → update `retrieved` → add
CHANGELOG entry → run `pytest`.

## 11. Sources (retrieved 2026-12-26)

1. Ember — Yearly Electricity Data (CC BY 4.0). ember-energy.org/data/yearly-electricity-data/
2. Ember intensity series as surfaced via World Power Monitor (worldpowermonitor.com) — same license.
3. IPCC AR5 WGIII Annex III, Table A.III.2 (2014) — technology lifecycle medians (coal 820,
   gas-CCGT 490, hydro 24, nuclear 12, solar-PV 41–48, wind 11–12, dedicated biomass 230 gCO₂e/kWh).
4. IGES List of Grid Emission Factors v11.7 (Mar 2026) — context only; not redistributed.
5. IFI Default Grid Factors v2.0 (2018) / v3.2 (2022), UNFCCC-hosted — Pakistan combined margin
   453/594 gCO₂/kWh (v2.0) — context only; not redistributed.
6. ISOM IGCEP 2025–35 (May 2025) — 0.278 kgCO₂/kWh FY2024-25 base case; planning projection.
7. NEPRA State of Industry Report FY2023-24; Renewables First *Pakistan Electricity Review 2025*
   (T&D 18.31%; FY generation scope discrepancy); AHL market reports; PACRA sector study (Mar 2025).
8. CodeCarbon docs & FAQ (docs.codecarbon.io) — approach study; not code; no endorsement implied.
9. Linux kernel powercap sysfs documentation; NVML API documentation (docs.nvidia.com).
