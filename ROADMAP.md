# Roadmap

## v0.2 (next)
- **Windows Energy Meter Interface (EMI) backend** — Windows 11 exposes RAPL counters natively,
  no admin needed (CodeCarbon uses it). Needs a test machine + wrapper code; deliberately not in v0.1.
- Monthly (monsoon/winter) profile variant; still labeled model, parameterized by month.
- Measured hourly profile: if NEPRA/NTDC/ISOM publishes dispatch data, ship it as `measured` profile.
- Optional RAM estimation (psutil virtual_memory × wattage/GB, documented).
- `gcpk run --share` for privacy-safe report aggregation? (No telemetry — would remain opt-in file export only.)

## v0.3+
- macOS powermetrics backend (documented sudo requirement)
- Per-process attribution on shared Linux hosts (cgroups/RAPL per-VM is unsolved; likely out forever)
- KE (K-Electric) vs national-grid regional factors
- Colab integration notes (GPU = NVML works there; CPU = TDP table per SKU)

## Explicit non-goals
- Real-time grid APIs, paid data (Electricity Maps etc.), dashboards (v0.1 scope cut), mobile
- Claiming "net zero" anything; this is an estimator, not an auditor
