"""Tiny CPU-burn workload for quickstart demos and benchmarks.

No third-party dependencies. Run:
    python examples/train_demo.py
or guarded:
    gcpk run -- python examples/train_demo.py
"""

from __future__ import annotations

import time


def main() -> None:
    # ~1-2 s of real CPU work: a toy "training loop" (pure Python on purpose).
    size = 400
    matrix = [[float((i * j) % 13) for j in range(size)] for i in range(size)]
    total = 0.0
    start = time.perf_counter()
    for _ in range(3):
        for row in matrix:
            total += sum(x * x for x in row)
    elapsed = time.perf_counter() - start
    print(f"done in {elapsed:.2f}s (checksum={total:.1f})")


if __name__ == "__main__":
    main()
