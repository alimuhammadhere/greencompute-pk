# Grid data — sources, licenses, verification

All files in this directory are **versioned** (`data_version` inside each file) and bundled
with the package so the library never makes network calls. Updates must bump `data_version`,
the `retrieved` date, and a `CHANGELOG.md` entry.

## `pak_grid_intensity.json` — grid carbon intensity by year
- **Source:** Ember, *Yearly Electricity Data* — https://ember-energy.org/data/yearly-electricity-data/
- **License:** CC BY 4.0 — attribution required, redistribution permitted. Attribution string is
  embedded in the file and shown in every report that uses it.
- **Method (Ember's, not ours):** full life-cycle CO₂-equivalent intensity of net generation,
  IPCC AR5-based technology factors, GWP-100, all GHGs. Not a combustion-only figure.
- **Update cadence:** Ember revises roughly twice a month. Values may drift ±a few gCO₂e/kWh.
- **Verification:** download the CSV from the Ember page, filter country = Pakistan, compare the
  "Emissions intensity (gCO₂/kWh)" column for Total generation. 2025 shown as 308 in two mirrors
  and 309 in one; we ship 308 and disclose this.

## `pak_generation_mix.json` — generation mix, demand, emissions (FY/CY per Ember)
- **Source:** Ember Yearly Electricity Data (CC BY 4.0), same URL.
- **Note:** 2025 solar (21.4%) is dominated by rooftop/net-metered PV; NEPRA's utility-scale
  figure (~1 TWh FY24) does **not** include it. Do not mix Ember and NEPRA numbers in one
  calculation. FY generation totals disagree across AHL (127.2 TWh), PACRA/Renewables First
  (~137.2 TWh) and Ember CY2024 (~151 TWh) due to scope (NTDC vs national incl. K-Electric) and
  fiscal vs calendar year. We use Ember consistently for intensity; NEPRA figures are context.

## `profile_modeled.json` — MODELED hourly profile (NOT MEASURED)
- **Data type:** model output, parameters embedded. There is **no** public hourly carbon
  intensity dataset for Pakistan (verified 2026-12-26). Any hourly figure claiming otherwise
  should be treated with suspicion.
- **Model:** solar bell (07–17, peak 12–13, strength 0.45) + evening peak bump (18–22, strength
  0.15), normalized so the daily mean equals the annual Ember intensity. Full formula and
  assumptions are in the file itself and in METHODOLOGY.md §5.
- **Confidence:** the *shape* (cheaper at noon, costlier in the evening) is robust; the absolute
  values are engineering judgement. Validate against NEPRA/NTDC/ISOM dispatch data if/when published.

## Sources researched but NOT redistributed (license or reliability unclear)
- **IGES List of Grid Emission Factors v11.7** (Mar 2026) — free download, citation requested;
  CDM combined/operating/build margins (context: Pakistan ≈ 0.547/0.682/0.322 tCO₂/MWh per older
  copies — **verify in the current spreadsheet**). Not a grid-average factor. Not redistributed.
- **IFI Default Grid Factors v2.0 (2018) / v3.2 (2022)** — UNFCCC-hosted; Pakistan combined margin
  453 gCO₂/kWh (firm) / 594 gCO₂/kWh (intermittent) in v2.0 — **verify**. For CDM crediting, not
  location-based Scope 2. Not redistributed.
- **ISOM IGCEP 2025–35** — models 0.278 kgCO₂/kWh for FY2024-25 (base case). A planning projection,
  **not a measured factor**. Cited for context only.
- **NEPRA State of Industry Report / Renewables First Pakistan Electricity Review 2025** — public
  reports; cited for T&D losses (~18.31% allowed 11.77%) and mix context; text/tables not copied.
- **IPCC AR5 WGIII Annex III, Table A.III.2** — technology lifecycle medians: coal 820, gas-CCGT 490,
  hydro 24, nuclear 12, solar-PV utility 48, onshore wind 11, offshore wind 12, dedicated biomass 230
  gCO₂e/kWh. Underlying basis of Ember's intensity. Used only in the METHODOLOGY cross-check.

## License summary
| Item | License | Redistribution in this repo |
|------|---------|------------------------------|
| Code | MIT | ✅ |
| Ember data (the two JSON files) | CC BY 4.0 | ✅ with embedded attribution |
| profile_modeled.json | MIT (our model) | ✅ |
| IPCC factor values (docs only) | IPCC reproduction policy (facts + citation) | ✅ cited, not copied |
| IGES / IFI / NEPRA figures | various; cited for context | ❌ not redistributed |
