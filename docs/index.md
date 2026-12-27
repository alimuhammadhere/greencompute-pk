# GreenCompute-PK

Energy measurement and **estimated** carbon footprint for Python/ML workloads — built for
Pakistan's grid, honest about uncertainty.

!!! warning "Honest labels everywhere
    Every number is `MEASURED` (hardware counters) or `ESTIMATED` (models), always with a source
    and an uncertainty note. Pakistan has no official measured grid emission factor; the bundled
    data are Ember's modeled estimates (CC BY 4.0) and the hourly profile is a labeled model.

## The three commands you need

```bash
pip install "greencompute-pk[nvml] @ git+https://github.com/alimuhammadhere/greencompute-pk.git"  # not on PyPI yet
gcpk run -- python train.py
gcpk schedule --duration 3h --deadline 24h --kwh 4.5
```

See [Quickstart](quickstart.md) · [Methodology](methodology.md) · [Data & sources](data-sources.md)

Zero telemetry, zero network calls, zero paid anything. MIT licensed; data under CC BY 4.0.
