# FAQ

**Is this "net zero"?** No. It measures and estimates; offsets are out of scope and out of fashion here.

**Why isn't my Windows laptop's energy read as hardware?** Windows 11 exposes RAPL via the Energy
Meter Interface; we haven't shipped an EMI backend yet (needs a tested implementation — see
ROADMAP). Set `--tdp-watts` to your CPU's real TDP for a better estimate.

**Can you meter my phone/Colab/VPS?** Not in v0.1. Colab: NVML works (GPU), CPU is estimate.

**Is the hourly profile real data?** No. It is a labeled model. There is no public hourly
Pakistan intensity dataset as of 2026-12-26. The shape is defensible; the decimals are not sacred.

**Can I trust the scheduler's "saved g CO₂e"?** Trust the direction; distrust the decimals. Both
emissions use the same profile, so the comparison is self-consistent but model-dependent.

**Why Ember and not the government factor?** The government publishes no measured factor;
IGCEP's 0.278 is a planning model; IGES/IFI published margins for CDM crediting, which GHG
Protocol Scope 2 forbids for location-based accounting. Ember is transparent, free, and CC BY 4.0.

**Does this call home?** Never. Zero network calls, zero telemetry. `grep -r "urllib\|requests\|httpx"`
in `src/` returns nothing on purpose.

**How do I report a bug?** Open an issue with the output of `gcpk info` and your OS. Do not
attach anything with personal data.
