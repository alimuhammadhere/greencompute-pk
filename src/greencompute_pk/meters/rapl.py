"""Intel/AMD RAPL meter via the Linux ``powercap`` sysfs interface.

Only package-level domains (``intel-rapl:<n>``) are read, to avoid double
counting when both package and core/uncore sub-domains are exposed. AMD CPUs
expose the same sysfs path (``intel-rapl``) since kernel 5.8.

Failure modes (all raise :class:`MeterUnavailable` so detection can fall back):

* Not Linux, or no ``powercap`` directory (most containers/VMs/WSL).
* No package domain is readable (files are root-only on stock distros after
  the 2020 energyside-channel mitigations).
* ``energy_uj`` disappears or is non-numeric between calls.

The RAPL counter wraps at ``max_energy_range_uj``; wraparound is handled by
modular arithmetic. Counter going *backwards* without a known range raises
:class:`MeterError` rather than returning a nonsense number.
"""

from __future__ import annotations

import platform
import re
from pathlib import Path

from greencompute_pk.meters.base import EnergyMeter, MeterError, MeterReading, MeterUnavailable

DEFAULT_ROOT = Path("/sys/class/powercap")
# Real sysfs uses "intel-rapl:<n>"; the hyphen form is accepted so the
# fake-sysfs tests can run on Windows, where ":" is illegal in paths.
_PKG_RE = re.compile(r"^intel-rapl[:\-]\d+$")
MICROJOULES_PER_JOULE = 1_000_000.0


def _package_domains(root: Path) -> list[Path]:
    """Return package-domain directories (``intel-rapl:<n>``, no sub-domains)."""
    if not root.is_dir():
        return []
    return sorted(p for p in root.iterdir() if _PKG_RE.match(p.name))


def _read_float(path: Path) -> float:
    try:
        return float(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError) as exc:  # unreadable file or junk content
        raise MeterUnavailable(f"cannot read {path}: {exc}") from exc


class RaplMeter(EnergyMeter):
    """Measures CPU package energy via RAPL. Linux only."""

    name = "rapl"
    measured = True

    def __init__(self, powercap_root: Path | str = DEFAULT_ROOT) -> None:
        self.root = Path(powercap_root)
        self._domains: list[Path] = []
        self._start_uj: dict[Path, float] = {}
        self._max_range_uj: dict[Path, float] = {}

    def _check_available(self) -> None:
        if platform.system() != "Linux" and self.root == DEFAULT_ROOT:
            raise MeterUnavailable("RAPL via powercap is only available on Linux")
        domains = _package_domains(self.root)
        if not domains:
            raise MeterUnavailable(
                f"no RAPL package domains found under {self.root} "
                "(container/VM, non-x86 host, or very old CPU)"
            )
        readable: list[Path] = []
        for d in domains:
            energy = d / "energy_uj"
            if not energy.is_file():
                continue
            try:
                _read_float(energy)
            except MeterUnavailable:
                continue
            readable.append(d)
        if not readable:
            raise MeterUnavailable(
                f"RAPL counters exist but are not readable (try: sudo chmod -R a+r {self.root}/*) "
                "— fall back to the estimate backend"
            )
        self._domains = readable

    def start(self) -> None:
        self._check_available()
        self._start_uj = {}
        self._max_range_uj = {}
        for d in self._domains:
            self._start_uj[d] = _read_float(d / "energy_uj")
            max_range = d / "max_energy_range_uj"
            self._max_range_uj[d] = _read_float(max_range) if max_range.is_file() else 0.0

    def stop(self) -> MeterReading:
        if not self._start_uj:
            raise MeterError("RaplMeter.stop() called before start()/after failure")
        total_joules = 0.0
        notes: list[str] = []
        for d, start_uj in self._start_uj.items():
            end_uj = _read_float(d / "energy_uj")
            max_range = self._max_range_uj.get(d, 0.0)
            delta = end_uj - start_uj
            if delta < 0:
                if max_range > 0:
                    delta = (end_uj + max_range - start_uj) % max_range
                    notes.append(f"counter wraparound on {d.name} was handled")
                else:
                    raise MeterError(
                        f"RAPL counter for {d.name} went backwards and no "
                        "max_energy_range_uj is available to correct it"
                    )
            total_joules += delta / MICROJOULES_PER_JOULE
        notes.append(
            "RAPL measures CPU package energy only; it excludes PSU losses, "
            "motherboard, RAM (DRAM sub-domain is not read in v0.1), fans, and disks"
        )
        notes.append(
            "RAPL is a hardware estimate of package energy, not a wall-power measurement; "
            "error vs wall power is typically several percent, unverified on your machine"
        )
        self._start_uj = {}
        return MeterReading(
            energy_joules=total_joules,
            backend=self.name,
            measured=True,
            source="Linux powercap RAPL (energy_uj, package domains)",
            notes=tuple(notes),
        )
