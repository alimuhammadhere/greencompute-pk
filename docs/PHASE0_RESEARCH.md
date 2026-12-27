# Phase 0 — Research & Design: GreenCompute-PK

**Date:** 2026-12-26 · **Status:** Complete (for v0.1) · **Author:** project author (with research assistance)

This document is the Phase 0 output required by the project brief: (1) a summary of existing
approaches to software energy estimation and their limits, (2) Pakistan grid data sources with
granularity / license / gaps, (3) an assumptions register, and (4) the METHODOLOGY.md outline.

All numbers below were found via web research on 2026-12-26. Anything uncertain is explicitly
flagged **[VERIFY]**. Nothing in this file may be quoted as fact without re-checking the cited
primary source, because Ember and government data are revised over time.

---

## 1. Existing approaches to software/energy estimation, and their limits

### 1.1 CodeCarbon (mlco2) — the closest existing tool
Approach, as documented by its own docs (not code we may copy; MIT/Apache status aside, we
study and cite, we do not copy):

- Energy = Σ over sampling intervals of `(CPU + GPU + RAM + ...) × Δt × PUE`. Sampling every
  15 s by default (`measure_power_secs`), integrated over time.
- **CPU backend preference order:**
  - Linux: Intel RAPL via `/sys/class/powercap/intel-rapl/...` (AMD supported since kernel 5.8;
    files are typically **root-only** after the 2020 kernel energy-side-channel mitigations, so
    on stock systems CodeCarbon silently falls back to estimation — often only visible as a log line).
  - Windows 11: **Energy Meter Interface (EMI)** — a documented OS mechanism for reading the same
    RAPL counters, no admin rights, no third-party driver (per CodeCarbon docs).
  - macOS: Apple `powermetrics` (needs sudo).
  - Fallback: detect CPU model → map to a TDP table (2000+ models) → `TDP × CPU utilization`
    (with a 50 %-of-TDP average assumption), else a global constant per-thread wattage.
- **GPU:** NVML via `nvidia-ml-py`. If NVML is unavailable, GPU energy is **not counted at all**
  (not estimated).
- **RAM:** modelled (5 W × DIMM count); on parts of RAPL DRAM domain is read directly.
- **Carbon:** `C` from location/cloud-provider lookup (Electricity Maps) or a configurable
  country; world-average **475 gCO2eq/kWh** when unknown; PUE default 1.0.
- CodeCarbon's own FAQ states the TDP×load fallback deviated from RAPL by roughly **−60 % to
  +190 %** on machines they profiled. Treat any estimate as order-of-magnitude, not measurement.

**Limits relevant to us:**
1. Pakistan is not a first-class region for their carbon lookup; users get the world average.
2. RAPL permission problem is common and only visible in logs.
3. Estimation fallback is crude (single TDP number, ignores RAM/fans/PSU).
4. No load-shedding awareness, no scheduling recommendation — out of scope for them, in scope for us.

### 1.2 Other approaches (context, not dependencies)
- **RAPL direct** (Linux powercap `energy_uj`, wraparound via `max_energy_range_uj`): package-level
  energy, typically within a few percent of the silicon's own counter, but **excludes PSU losses,
  motherboard, fans, disks, display**. Not available in most VMs/containers/WSL; root-only on stock
  Linux. AMD included since kernel 5.8 (counter still lives under the `intel-rapl` sysfs name).
- **NVML (NVIDIA)**: `nvmlDeviceGetPowerUsage` (milliwatts, sampled) and, on many driver/GPU combos,
  a cumulative energy counter (`nvmlDeviceGetTotalEnergyConsumption`, millijoules). GPU packages only;
  consumer cards report board power, datacenter cards do too; per-process attribution does not exist —
  GPU power is host-wide (a laptop GPU is dedicated to this machine, so that is fine).
- **Wall-power meter** (e.g., plug meter): the actual reference for validation. Lab-grade truth,
  but out of scope for zero-cost dev; Phase 6 borrows one if possible.
- **Model-based (TDP×load)**: no hardware access needed, works everywhere, worst accuracy
  (±30–60 % realistic on a laptop, can be worse). Clearly must be labeled an estimate.
- **PUE**: applies to datacenter facilities, not a laptop on a desk in Lahore. We default PUE=1.0
  and say so.

### 1.3 What we deliberately do differently
1. Pakistan-first grid intensity data, versioned, with a per-value source, and **explicitly labeled
   as Ember lifecycle estimates**, not fake "live" data.
2. The time-of-day profile is shipped as a **labeled MODELED PROFILE** with documented assumptions,
   never as "measured" data.
3. A scheduler that recommends the lowest-carbon start window, with optional user-supplied
   load-shedding windows — this does not exist in CodeCarbon.
4. Every report carries `measured|estimated`, an uncertainty note, and a source string.

---

## 2. Pakistan grid data sources — granularity, license, gaps

| # | Source | Data | Granularity | License / terms | Redistribution | Our use |
|---|--------|------|-------------|-----------------|----------------|---------|
| 1 | **Ember Yearly Electricity Data** (ember-energy.org), last updated ~Dec 2026 | Country intensity (gCO2e/kWh), generation mix by fuel, demand, emissions; monthly data also exists | Annual (monthly also available) | **CC BY 4.0** — attribution required | ✅ Yes, with attribution | **Primary source** for `intensity.py` and mix data. Values cited below. |
| 2 | Ember World Wide Power Monitor (worldpowermonitor.com) | Same Ember data, convenient view | Annual | CC BY 4.0 (states "Source: Ember … CC BY 4.0") | ✅ with attribution | Cross-check of values |
| 3 | **IPCC AR5 WGIII Annex III, Table A.III.2** (2014) | Technology lifecycle GHG medians (gCO2e/kWh) | Per technology | IPCC reproduction policy; obtained from public copies; facts + median values cited | ⚠️ Numbers with citation are fine; we do not copy IPCC prose wholesale | Factors used in the *derived cross-check* only |
| 4 | **IGES List of Grid Emission Factors v11.7** (Mar 2026) | CDM-era grid EFs; for Pakistan one secondary table shows combined/operating/build margins ≈ 0.547 / 0.682 / 0.322 tCO2/MWh **[VERIFY in the actual spreadsheet]** | Per country | Free download; citation requested | ⚠️ Redistribution terms unclear → **we do not redistribute the file**, we only cite | Context/comparison only |
| 5 | **IFI Default Grid Factors v2.0 (2018) / v3.2 (Apr 2022)** (UNFCCC site) | Pakistan: combined margin **453 gCO2/kWh (firm)** / **594 gCO2/kWh (intermittent)** (v2.0) **[VERIFY]** | Per country | Free, citation requested | ⚠️ Cite only, do not redistribute | Context/comparison only |
| 6 | **ISOM IGCEP 2025–35** (May 2025) | Models **0.278 kgCO2/kWh** for FY2024-25 (base case) | Planning model | Public NEPRA-adjacent document | ⚠️ Planning model, **not a measured factor**; cite, don't embed as truth | Context only |
| 7 | **NEPRA State of Industry Report / Pakistan Electricity Review (Renewables First, 2025)** | FY24: ~127–137 TWh generated (sources disagree — see gaps), hydro 29%, RLNG 22%, nuclear ~17%, T&D losses ~18.3% (allowed 11.77%) | FY (Jul–Jun), monthly tables inside | Public reports; facts not copyrightable, prose/tables verbatim are — we cite, we don't copy | ✅ numbers with citation | Cross-check; T&D loss note |
| 8 | NEPRA / ISOM / NTDC hourly or real-time dispatch | Hourly intensity | Would be ideal | No authoritative public hourly Pakistan factor found | — | **Does not exist publicly → hourly data must be modeled** |
| 9 | Electricity Maps (commercial) | Live + historical 5-min intensity | Real-time | **Paid** → out of scope (zero budget) | ❌ | Not used |

### Ember values used in v0.1 (retrieved 2026-12-26)
- Intensity (gCO2e/kWh, net generation, lifecycle): 2021 **453** · 2022 **401** · 2023 **365** ·
  2024 **334** · 2025 **308** (one mirror shows **309** for 2025 — dataset is revised twice monthly;
  **[VERIFY]** at ember-energy.org before relying on it in a report you publish).
- 2025 mix: Hydro 23.1% · Gas 23.0% · Solar 21.4% · Coal 14.5% · Nuclear 14.0% · Wind 2.2% ·
  Other fossil 1.5% · Bioenergy 0.4% · (low-carbon ≈ 61%).
- 2024 mix: Gas 28.0% · Hydro 25.4% · Nuclear 15.3% · Coal 13.4% · Solar 13.1% · Wind 2.1% ·
  Other fossil 2.2% · Bioenergy 0.5%.
- Generation: 2024 ≈ **151 TWh**, demand ≈ 152 TWh · 2025 ≈ **171 TWh** generated, 172 TWh demand ·
  power-sector emissions 2025 ≈ **52.7 MtCO2**.

### Gaps and discrepancies (honest register)
1. **No official measured Pakistan grid EF.** Ember is a *modeled lifecycle estimate* (IPCC-AR5-based
   factors × mix), not a measurement. IGCEP's 0.278 is a *planning projection*. IGES/IFI are CDM
   *margins* for crediting renewables, not grid averages, and GHG Protocol guidance says not to use
   margins for location-based Scope 2 accounting. → We ship Ember as the default **and label it**.
2. **FY generation total disagreement:** AHL/news report FY24 = 127,165 GWh; PACRA and Renewables
   First cite ~137,196 GWh; Ember's calendar-2024 figure ≈ 151 TWh. Scope differences (NTDC-only vs.
   national incl. K-Electric; FY vs CY) explain most of it. → We document, we do not silently pick.
3. **No public hourly Pakistan intensity.** Any time-of-day curve is a **model**. Ours is in
   `src/greencompute_pk/grid/profile.py` + `grid/data/profile_modeled.json`, clearly labeled.
4. **Solar 21.4% (2025, Ember) vs ~1 TWh utility-scale (NEPRA, FY24):** Ember's number is dominated
   by **rooftop/net-metered solar**, which NEPRA's utility report largely does not count. → Use
   Ember for intensity; use NEPRA for context; do not mix them in one calculation.
5. **T&D losses ~18 %** are *not* in Ember's per-kWh intensity (it's per net generation). Including
   losses would multiply Scope-2 intensity-equivalent consumption by ~1.18. We leave them out of the
   default and document how to add them (Scope 3 Category 3), never silently.

---

## 3. Assumptions register (v0.1)

| ID | Assumption / decision | Why | Uncertainty / verification path |
|----|----------------------|-----|-------------------------------|
| A1 | Default intensity = Ember country average for the requested/latest year | Best free, redistributable, attribution-clean source | Verify at ember-energy.org; user may pass `--intensity` or a custom file |
| A2 | Hourly profile is a **model**, multiplier normalized so daily mean = annual intensity | No public hourly PK data | Label everywhere; cross-check vs. Electricity Maps (paid) or NEPRA dispatch if/when published |
| A3 | Midday depression driven by solar (bell 07–17, peak 12–13); evening bump 18–22 (peakers) | Pakistan demand peak is residential evening; solar is daytime | Magnitudes are modeling choices, tunable in `profile_modeled.json`; labeled MODELED |
| A4 | Laptop/desktop runs on grid = average grid (no rooftop-solar net-metering accounting) | We know nothing of the user's supply | User with net-metered rooftop solar should pass custom low intensity |
| A5 | Energy counters measure the *whole package/socket*, not the process | RAPL/NVML are host-wide | Shared-machine attribution is out of scope v0.1 |
| A6 | TDP×utilization estimate: P = TDP×(idle_f + (1−idle_f)×util), idle_f=0.1 default | Simple, documented, zero-cost | **±30–60 %** typical; label estimate; user sets `--tdp-watts` |
| A7 | PUE = 1.0 default | Home/office/Colab-laptop ≠ datacenter | User sets `--pue` for datacenter use |
| A8 | gCO2e (lifecycle) vs gCO2 (combustion): we carry CO2e and say so | Ember is lifecycle CO2e | Mixing bases between sources is a reporting error — we don't |
| A9 | Imports from Iran are not separately modeled (small, ~1 %) | No reliable data | Documented gap; affects ≤1–2 % error |
| A10 | Zero telemetry, zero network calls in the library | Hard constraint #6 | CI greps for `requests`/`urllib` in src/ |
| A11 | pynvml (BSD) optional dependency `greencompute-pk[nvml]`; import is lazy | Works with no GPU | NVML shows host-wide GPU power |
| A12 | License = MIT for code; Ember data redistributed under CC BY 4.0 with attribution | User requirement | SOURCES.md ships attribution inside wheel |
| A13 | Windows 11 RAPL-equivalent (EMI) **not implemented in v0.1** | Avoid shipping untested native code in a beginner-maintained repo | Tracked as future backend; see ROADMAP |
| A14 | No sub-national (DISCO) or seasonal modeling in v0.1 | Data unavailable/paid | Monthly/regional profile = v0.2 candidate |

---

## 4. METHODOLOGY.md outline (built out fully in Phase 7)

1. Scope & definitions (measured vs estimated; g vs kg; kWh)
2. Energy backends: RAPL (Linux), NVML (NVIDIA), TDP×util estimate — formulas, wraparound handling,
   fallback order, per-backend uncertainty
3. From energy to carbon: E[kWh] × I[gCO2e/kWh] × PUE; unit algebra; worked example
4. Pakistan grid data: source selection rationale (Ember CC BY 4.0), values table, mix table,
   what lifecycle CO2e means, T&D losses exclusion, NEPRA vs Ember discrepancies
5. Modeled hourly profile: formula, parameters, normalization, worked example, why it is NOT
   measured data, how to validate/replace it
6. Scheduler: sliding-window algorithm, interpolation, load-shedding constraint, complexity,
   optimality guarantees & limits (greedy per-candidate optimal given the profile; not a global
   dispatch optimizer)
7. Validation & benchmarks plan (Phase 6): methodology vs CodeCarbon, wall-meter comparison,
   expected error reporting
8. Limitations & out-of-scope (lifecycle hardware emissions, shared machines, VMs, microgrids)
9. Assumptions register (mirror of §3) · 10. Changelog of data file versions · 11. Sources (§2)

## 5. Decisions where I need your eyes (not blockers — defaults chosen)
- Default license **MIT** (you said MIT or Apache-2.0).
- Default CLI name `gcpk`, package `greencompute-pk`, import `greencompute_pk`.
- Default year for intensity: latest available (2025) unless `--intensity-year` given.
- Windows EMI backend deferred to v0.2 rather than shipped untested.
