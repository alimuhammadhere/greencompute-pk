"""Shared fixtures/helpers. No network, no real hardware required."""

from __future__ import annotations


def make_powercap_tree(root, domains: dict[str, tuple[int, int]]) -> None:
    """Create fake RAPL powercap domains under ``root``.

    ``domains`` maps domain dirname -> (energy_uj, max_energy_range_uj).
    Sub-domains (e.g. intel-rapl:0:0) are created as siblings when requested
    via keys containing two colons — they must be ignored by the reader.
    """
    for name, (energy, max_range) in domains.items():
        d = root / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "energy_uj").write_text(str(energy), encoding="ascii")
        (d / "max_energy_range_uj").write_text(str(max_range), encoding="ascii")


def make_fake_pynvml(monkeypatch, *, count=1, power_mw=60_000, total_mj=1_000_000):
    """Install a controllable fake ``pynvml`` module into sys.modules."""
    import sys
    import types

    state = {"total_mj": total_mj, "power_mw": power_mw}
    fake = types.ModuleType("pynvml")
    fake.nvmlInit = lambda: None  # type: ignore[attr-defined]
    fake.nvmlShutdown = lambda: None  # type: ignore[attr-defined]
    fake.nvmlDeviceGetCount = lambda: count  # type: ignore[attr-defined]
    fake.nvmlDeviceGetHandleByIndex = lambda idx: f"gpu-{idx}"  # type: ignore[attr-defined]
    fake.nvmlDeviceGetTotalEnergyConsumption = lambda handle: state["total_mj"]  # type: ignore[attr-defined]
    fake.nvmlDeviceGetPowerUsage = lambda handle: state["power_mw"]  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pynvml", fake)
    return state, fake


def make_fake_pynvml_without_counters(monkeypatch, *, count=1, power_mw=60_000):
    """Fake pynvml that lacks the cumulative energy counter (older drivers)."""
    import sys
    import types

    state = {"power_mw": power_mw}
    fake = types.ModuleType("pynvml")
    fake.nvmlInit = lambda: None  # type: ignore[attr-defined]
    fake.nvmlShutdown = lambda: None  # type: ignore[attr-defined]
    fake.nvmlDeviceGetCount = lambda: count  # type: ignore[attr-defined]
    fake.nvmlDeviceGetHandleByIndex = lambda idx: f"gpu-{idx}"  # type: ignore[attr-defined]
    fake.nvmlDeviceGetPowerUsage = lambda handle: state["power_mw"]  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pynvml", fake)
    return state
