# Grid data & sources

The canonical, versioned register ships with the package at
`src/greencompute_pk/grid/data/SOURCES.md` (inside the wheel, so attribution survives
`pip install`). Summary:

| Dataset | Used for | License | Redistribution |
|---|---|---|---|
| Ember Yearly Electricity Data | Pakistan intensity by year (2000–2025), mix, demand, emissions | CC BY 4.0 | ✅ embedded attribution |
| IPCC AR5 WGIII Annex III Table A.III.2 | Technology lifecycle medians (coal 820, gas-CCGT 490, hydro 24, nuclear 12, solar 41–48, wind 11–12, biomass 230 gCO₂e/kWh) | IPCC reproduction policy (facts + citation) | Cited |
| IGES Grid Emission Factors v11.7 (Mar 2026) | Context (CDM margins) | Free download | ❌ cited, not redistributed |
| IFI Default Grid Factors v2.0/v3.2 | Context (CDM margins) | Free, citation requested | ❌ cited, not redistributed |
| ISOM IGCEP 2025–35 | Context (0.278 kgCO₂/kWh FY24-25 planning base case) | Public document | Cited |
| NEPRA SOIR FY2023-24 / Renewables First PER 2025 | Context: T&D losses 18.31%, FY generation totals | Public reports | Cited, not copied |

**No hourly Pakistan intensity exists publicly.** `profile_modeled.json` is our labeled model.
See [Methodology §5](methodology.md) and the full register in the repository.
