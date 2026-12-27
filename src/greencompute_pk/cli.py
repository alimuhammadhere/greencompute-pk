"""``gcpk`` — the GreenCompute-PK command-line interface.

Quick tour:

    gcpk run -- python train.py     # measure a command's energy + emissions
    gcpk intensity                  # bundled Pakistan intensity table + mix
    gcpk schedule --duration 3h --deadline 24h
    gcpk info                       # what this machine supports (bug reports!)
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

import greencompute_pk
from greencompute_pk.grid.intensity import get_generation_mix, get_intensity, list_intensities
from greencompute_pk.grid.profile import load_profile_file, modeled_profile
from greencompute_pk.report.formats import render_terminal, to_json, write_report
from greencompute_pk.scheduler import find_windows, load_outages
from greencompute_pk.tracker import EnergyTracker

app = typer.Typer(
    name="gcpk",
    help="Measure energy & estimated CO₂e of code with Pakistan-specific grid data. "
    "All estimates carry source + uncertainty notes. No network calls.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()
_err = Console(stderr=True)

_DURATION_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*(s|sec|secs|second|m|min|mins|minute|h|hr|hrs|hour|d|day|days)$", re.IGNORECASE)
_UNIT_HOURS = {"s": 1 / 3600, "m": 1 / 60, "h": 1.0, "d": 24.0}


def parse_duration(text: str) -> timedelta:
    """Parse '90m', '3h', '2d', '1.5h', '30s' into a timedelta (local naive)."""
    m = _DURATION_RE.match(text.strip())
    if not m:
        raise typer.BadParameter(f"could not parse duration {text!r} (examples: 90m, 3h, 2d)")
    value = float(m.group(1))
    unit = m.group(2).lower()
    hours = _UNIT_HOURS[unit[0]]
    return timedelta(hours=value * hours)


def parse_deadline(text: str, now: datetime) -> datetime:
    """Parse a relative duration ('24h') or an ISO 8601 datetime as the deadline."""
    try:
        return now + parse_duration(text)
    except typer.BadParameter:
        pass
    try:
        return datetime.fromisoformat(text.strip()).replace(tzinfo=None)
    except ValueError as exc:
        raise typer.BadParameter(
            f"deadline must be a duration like '24h' or an ISO datetime, got {text!r}"
        ) from exc


@app.command()
def version() -> None:
    """Print the version and bundled data versions."""
    console.print(f"greencompute-pk {greencompute_pk.__version__}")


@app.command()
def info() -> None:
    """Show platform, Python, bundled data versions and meter auto-detection."""
    import platform

    from greencompute_pk.meters.detect import select_meters

    console.print(f"[bold]greencompute-pk[/] {greencompute_pk.__version__}")
    console.print(f"Python {platform.python_version()} on {platform.platform()}")
    gi = get_intensity(None)
    console.print(f"Bundled Ember data: intensity year {gi.year} = {gi.gco2e_per_kwh:g} gCO₂e/kWh "
                  f"(retrieved {gi.retrieved}, CC BY 4.0)")
    selection = select_meters("auto", gpu=True)
    console.print("Meter auto-detection:")
    for note in selection.notes:
        console.print(f"  • {note}")
    console.print("[dim]GPU is counted only when NVML is importable and a GPU is present.[/]")


@app.command()
def intensity(
    year: int | None = typer.Option(None, help="Show this year only (default: all years)."),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable output."),
) -> None:
    """Print the bundled Pakistan grid intensity table and latest generation mix."""
    if as_json:
        payload = {
            "unit": "gCO2e/kWh",
            "license": "CC BY 4.0 (Ember)",
            "years": {str(r.year): r.gco2e_per_kwh for r in list_intensities()},
            "latest_mix": get_generation_mix(None),
        }
        print(json.dumps(payload, indent=2))  # plain print: rich would wrap long lines
        return
    if year is not None:
        gi = get_intensity(year)
        console.print(f"[bold]Pakistan {year}:[/] {gi.gco2e_per_kwh:g} gCO₂e/kWh")
        console.print(f"[dim]{gi.source}; note: {gi.note}[/]")
        return
    table = Table(title="Pakistan grid intensity (Ember, gCO₂e/kWh)")
    table.add_column("Year", justify="right")
    table.add_column("gCO₂e/kWh", justify="right")
    for r in list_intensities():
        marker = " ← latest" if r.year == get_intensity(None).year else ""
        table.add_row(str(r.year), f"{r.gco2e_per_kwh:g}{marker}")
    console.print(table)
    mix = get_generation_mix(None)
    console.print(f"[bold]Generation mix {mix['year']}[/] (% of generation, Ember, CC BY 4.0):")
    for fuel, share in sorted(mix["mix_percent"].items(), key=lambda kv: -kv[1]):
        console.print(f"  {fuel:<14} {share:>5.1f}%")
    console.print(f"[dim]Generation {mix['generation_twh']} TWh · demand {mix['demand_twh']} TWh · "
                  f"power-sector emissions {mix['power_sector_emissions_mtco2']} MtCO₂[/]")
    console.print("[yellow]Lifecycle CO₂e estimates compiled by Ember, not measurements. "
                  "T&D losses excluded. See grid/data/SOURCES.md.[/]")


@app.command(
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
)
def run(
    ctx: typer.Context,
    backend: str = typer.Option("auto", help="CPU meter policy: auto | rapl | estimate | nvml."),
    tdp_watts: float | None = typer.Option(None, help="CPU TDP (watts) for the estimate backend."),
    pue: float = typer.Option(1.0, help="Power Usage Effectiveness multiplier (1.0 for laptops)."),
    intensity_year: int | None = typer.Option(None, help="Bundled Ember year to use (default: latest)."),
    intensity: float | None = typer.Option(None, help="Override grid intensity (gCO₂e/kWh). Value unverified."),
    no_gpu: bool = typer.Option(False, "--no-gpu", help="Do not meter the NVIDIA GPU."),
    sample_interval: float = typer.Option(0.5, help="Sampling interval (seconds)."),
    report: str = typer.Option("terminal", help="terminal | json | csv | none"),
    output: Path | None = typer.Option(None, help="Write report to this file (.json/.csv)."),
) -> None:
    """Run a command and report its energy use and estimated emissions.

    Example:  gcpk run -- python train.py
    """
    cmd = [a for a in ctx.args]
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        raise typer.BadParameter("nothing to run. Usage: gcpk run -- python train.py")

    tracker = EnergyTracker(
        backend,
        tdp_watts=tdp_watts,
        pue=pue,
        intensity_gco2e_per_kwh=intensity,
        intensity_year=intensity_year,
        sample_interval=sample_interval,
        gpu=not no_gpu,
    )
    try:
        tracker.start()
    except Exception as exc:
        _err.print(f"[red]failed to start meters:[/] {exc}")
        raise typer.Exit(code=2) from exc

    try:
        proc = subprocess.call(cmd)
    except FileNotFoundError:
        tracker.stop()
        _err.print(f"[red]command not found:[/] {cmd[0]!r}")
        raise typer.Exit(code=127) from None

    result = tracker.stop()
    if report == "terminal":
        render_terminal(result)
    elif report == "json":
        print(to_json(result))
    elif report in ("csv", "none"):
        if report == "csv":
            from greencompute_pk.report.formats import to_csv

            print(to_csv(result))
    else:
        _err.print(f"[yellow]unknown --report {report!r}; use terminal|json|csv|none[/]")
    if output is not None:
        write_report(result, str(output), fmt=output.suffix.lstrip(".") or None)
        console.print(f"[dim]report written to {output}[/]")
    raise typer.Exit(code=proc)


@app.command()
def schedule(
    duration: str = typer.Option(..., help="Job length, e.g. 3h, 90m, 2d."),
    deadline: str = typer.Option("24h", help="Must finish by this: duration from now ('24h') or ISO datetime."),
    kwh: float = typer.Option(1.0, help="Expected energy of the job (kWh). Savings scale with this."),
    profile: str = typer.Option("modeled", help="'modeled' or a path to a 24-value profile JSON."),
    intensity_year: int | None = typer.Option(None, help="Ember year for the modeled profile anchor."),
    load_shedding: Path | None = typer.Option(None, "--load-shedding", help="CSV/JSON of outage windows to avoid or flag."),
    mode: str = typer.Option("flag", help="Outage handling: flag | avoid"),
    resolution_minutes: float = typer.Option(30.0, help="Candidate start step (minutes)."),
    top: int = typer.Option(5, help="How many ranked windows to print."),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable output."),
) -> None:
    """Recommend the lowest-carbon start window for a heavy job.

    Example:  gcpk schedule --duration 3h --deadline 24h --kwh 4.5
    """
    now = datetime.now()
    dur = parse_duration(duration)
    end_by = parse_deadline(deadline, now)
    try:
        prof = modeled_profile(intensity_year) if profile == "modeled" else load_profile_file(profile)
    except (ValueError, FileNotFoundError, KeyError) as exc:
        _err.print(f"[red]could not load profile:[/] {exc}")
        raise typer.Exit(code=2) from exc
    outages = load_outages(load_shedding) if load_shedding else None
    try:
        windows = find_windows(
            prof,
            duration=dur,
            end_by=end_by,
            now=now,
            kwh=kwh,
            resolution_minutes=resolution_minutes,
            outages=outages,
            mode=mode,
            top=top,
        )
    except ValueError as exc:
        _err.print(f"[red]{exc}[/]")
        raise typer.Exit(code=2) from exc
    if not windows:
        _err.print("[red]no feasible window found (every candidate overlaps an avoided outage)[/]")
        raise typer.Exit(code=3)

    if as_json:
        payload = {
            "profile": prof.data_type,
            "assumed_energy_kwh": kwh,
            "windows": [w.as_dict() for w in windows],
            "assumptions": list(prof.notes) if prof.notes else ["modeled profile; see METHODOLOGY.md"],
        }
        print(json.dumps(payload, indent=2))  # plain print: rich would wrap long lines
        return

    best = windows[0]
    console.print()
    console.rule("[bold]Lowest-carbon start window")
    console.print(f"Profile: [yellow]{prof.data_type}[/]")
    console.print(f"Best start: [bold]{best.start.strftime('%a %Y-%m-%d %H:%M')}[/] "
                  f"→ finishes {best.end.strftime('%H:%M')}")
    console.print(f"Average intensity in window: {best.avg_intensity_gco2e_per_kwh:.1f} gCO₂e/kWh")
    console.print(f"Expected emissions (@{kwh:g} kWh): [bold]{best.emissions_g:.2f} g CO₂e[/]")
    verdict = "lower" if best.saving_vs_now_g >= 0 else "higher"
    console.print(f"vs starting now: {abs(best.saving_vs_now_g):.2f} g CO₂e {verdict} "
                  f"({abs(best.saving_percent):.1f}%)")
    if best.outage_overlaps:
        console.print(f"[yellow]⚠ overlaps outage window(s): {', '.join(best.outage_overlaps)}[/]")
    if len(windows) > 1:
        table = Table(title=f"Top {len(windows)} windows (best first)")
        table.add_column("Start")
        table.add_column("Avg gCO₂e/kWh", justify="right")
        table.add_column("Emissions (g)", justify="right")
        table.add_column("Saved vs now", justify="right")
        for w in windows:
            table.add_row(
                w.start.strftime("%a %H:%M"),
                f"{w.avg_intensity_gco2e_per_kwh:.1f}",
                f"{w.emissions_g:.2f}",
                f"saved {w.saving_vs_now_g:.2f} g",
            )
        console.print(table)
    console.print("\n[bold]Assumptions (read before trusting the saving):[/]")
    for note in prof.notes[:6]:
        console.print(f"  • {note}")
    console.print("  • Savings are computed inside the same profile; real grids vary hour to hour.")
    console.print("  • Constant power draw assumed across the job.")
    console.print()


def main() -> None:
    app()


if __name__ == "__main__":
    main()
