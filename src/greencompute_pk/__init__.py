"""GreenCompute-PK — energy & estimated carbon footprint for Python code, Pakistan-aware.

Zero telemetry, zero network calls. Every estimate is labeled measured|estimated and
carries a source and an uncertainty note.
"""

from greencompute_pk.tracker import EnergyReport, EnergyTracker, measure, track_energy

__version__ = "0.1.0"

__all__ = [
    "EnergyReport",
    "EnergyTracker",
    "measure",
    "track_energy",
    "__version__",
]
