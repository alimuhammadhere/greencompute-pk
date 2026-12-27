# Benchmarks & validation (Phase 6) — read this before trusting any number

This directory defines **how** GreenCompute-PK will be validated. It does not, by itself,
prove accuracy. There is no wall-power lab in this repo.

## 1. What gets compared, and why

| Comparison | Purpose | What it can show | What it cannot |
|---|---|---|---|
| Same workload, GreenCompute-PK vs CodeCarbon | Sanity check / bug catch | Order-of-magnitude agreement | Which one is "true" — both fall back to TDP×load when RAPL is absent |
| GreenCompute-PK vs wall-power meter | Ground truth | Real error margin for CPU estimate (RAPL rarely exposes PSU losses) | Anything about the grid intensity side (that is a *data* problem, not a meter problem) |
| Energy joules vs kWh math | Arithmetic check | Unit correctness | Model correctness |

## 2. The wall-power protocol (borrow a plug meter)

1. Use a plug-in power meter with watt-hour accumulation (e.g., any "kill-a-watt"-class device;
   zero-cost to borrow). Note: it measures board-level power including PSU losses — that is the
   honest reference the laptop user actually pays for.
2. Baseline: laptop idle, screen as-is, for 10 minutes → `baseline_W`.
3. Run a known GPU burn (e.g., `torch` matmul loop, or `nvidia-smi --loop-ms=500` during
   `python examples/train_demo.py`) for 10 minutes → `load_Wh` from the meter and
   `baseline_Wh = baseline_W × 1/6 h`.
4. Compare with what GreenCompute-PK reports (`cpu_joules`+`gpu_joules`). Report:
   - absolute error Wh and % for GPU energy (NVML vs Δ meter),
   - absolute error Wh and % for CPU energy (RAPL or estimate vs Δ meter),
   - whether NVML under-reports (it typically misses PSU losses of 10–20% — that gap is real
     and must not be presented as a bug in either meter).
5. Write results to `benchmarks/RESULTS.md` with: machine, CPU model, TDP setting used,
   NVIDIA driver version, AC/DC, whether RAPL was readable, sample intervals, and the raw
   meter readings. **No result is valid without those.**

## 3. Comparing intensity estimates (data problem, not meter problem)

- Ember's Pakistan figure is a modeled lifecycle estimate. We report it *with* that label.
- A different-looking number from another source (IGES/IFI margins, IGCEP's 0.278 planning
  figure) is **not a contradiction** — they answer different questions (average vs margin vs
  planning). METHODOLOGY.md §4 explains. If you reconcile them, write it up as an issue, not
  as a silent edit to the data file.

## 4. Publishing results honestly

`RESULTS.md` must contain: hardware, config, both tools' outputs verbatim, the error in Wh and %,
and a one-paragraph honest interpretation (e.g., "on this CPU-only container without RAPL, both
tools estimate from TDP×load; outputs differ because the TDP tables differ; neither is validated
against the wall"). Never round an error away. If the estimate is off by 60%, print 60%.
