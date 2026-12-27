"""Output formats: JSON, CSV, and a human-readable terminal summary.

Every format carries the same honesty payload: ``measured`` flag, backend,
intensity source, and all uncertainty notes — the terminal version renders
them prominently; machine formats keep them as fields.
"""

from __future__ import annotations

import csv
import io
import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from greencompute_pk.tracker import EnergyReport

FIELD_ORDER = [
    "tool", "version", "measured", "backend",
    "energy_kwh", "energy_joules", "cpu_joules", "gpu_joules",
    "duration_seconds", "pue",
    "intensity_gco2e_per_kwh", "intensity_year", "intensity_source", "intensity_note",
    "emissions_g", "emissions_kg",
    "started_at_utc",
    "uncertainty_notes", "selection_notes",
]


def report_to_dict(report: EnergyReport) -> dict[str, Any]:
    d: dict[str, Any] = {
        "tool": report.tool,
        "version": report.version,
        "measured": report.measured,
        "backend": report.backend,
        "energy_kwh": report.energy_kwh,
        "energy_joules": report.energy_joules,
        "cpu_joules": report.cpu_joules,
        "gpu_joules": report.gpu_joules,
        "duration_seconds": report.duration_seconds,
        "pue": report.pue,
        "intensity_gco2e_per_kwh": report.intensity_gco2e_per_kwh,
        "intensity_year": report.intensity_year,
        "intensity_source": report.intensity_source,
        "intensity_note": report.intensity_note,
        "emissions_g": report.emissions_g,
        "emissions_kg": report.emissions_kg,
        "started_at_utc": report.started_at_utc,
        "uncertainty_notes": list(report.uncertainty_notes),
        "selection_notes": list(report.selection_notes),
    }
    return d


def to_json(report: EnergyReport, *, indent: int | None = 2) -> str:
    return json.dumps(report_to_dict(report), indent=indent, ensure_ascii=False)


def to_csv(report: EnergyReport) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["field", "value"])
    d = report_to_dict(report)
    for key in FIELD_ORDER:
        value = d[key]
        if isinstance(value, list):
            value = "; ".join(str(v) for v in value)
        writer.writerow([key, value])
    return buf.getvalue()


def render_terminal(report: EnergyReport) -> None:
    """Pretty-print the report with the honesty label front and center."""
    from rich import box
    from rich.console import Console
    from rich.table import Table

    console = Console()
    label = "[bold green]MEASURED[/] (hardware counters)" if report.measured else (
        "[bold yellow]ESTIMATED[/] (model — not a measurement)"
    )
    console.print()
    console.rule(f"[bold]GreenCompute-PK[/] — {label}")
    table = Table(box=box.ROUNDED, show_header=True, header_style="bold")
    table.add_column("Field")
    table.add_column("Value", justify="right")
    table.add_row("Backend(s)", report.backend)
    table.add_row("Energy", f"{report.energy_kwh:.6f} kWh  ({report.energy_joules:.1f} J)")
    table.add_row("  of which CPU / GPU", f"{report.cpu_joules:.1f} J / {report.gpu_joules:.1f} J")
    table.add_row("Wall time", f"{report.duration_seconds:.2f} s")
    table.add_row("Grid intensity", f"{report.intensity_gco2e_per_kwh:g} gCO₂e/kWh ({report.intensity_year})")
    table.add_row("PUE", f"{report.pue:g}")
    table.add_row("[bold]Estimated emissions[/]", f"[bold]{report.emissions_g:.2f} g CO₂e[/]  ({report.emissions_kg:.6f} kg)")
    console.print(table)
    console.print(f"[dim]Intensity source: {report.intensity_source}[/]")
    if report.uncertainty_notes:
        console.print("[yellow]Uncertainty / honesty notes:[/]")
        for note in report.uncertainty_notes:
            console.print(f"  [yellow]•[/] {note}")
    if report.selection_notes:
        console.print("[dim]Backend selection:[/]")
        for note in report.selection_notes:
            console.print(f"  [dim]•[/] {note}")
    console.print()


def write_report(report: EnergyReport, path: str, fmt: str | None = None) -> None:
    """Write report to ``path``; format inferred from extension unless ``fmt`` given."""
    fmt = (fmt or path.rsplit(".", 1)[-1]).lower()
    if fmt == "json":
        content = to_json(report)
    elif fmt == "csv":
        content = to_csv(report)
    else:
        raise ValueError(f"unsupported report format: {fmt!r} (use json or csv)")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
