# Examples

- `train_demo.py` — dependency-free CPU workload:
  `gcpk run --tdp-watts 35 -- python examples/train_demo.py`
- `loadshedding_example.csv` — sample outage file for:
  `gcpk schedule --duration 3h --deadline 24h --load-shedding examples/loadshedding_example.csv --mode avoid`
