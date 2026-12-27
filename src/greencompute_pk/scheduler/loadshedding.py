"""Outage / load-shedding windows supplied by the user (never fetched).

Formats (times are interpreted as **local wall-clock**; naive or aware inputs
are accepted, awareness is stripped at parse time so mixed inputs cannot
crash comparisons):

* **CSV** — header ``start,end[,label]`` with ISO 8601 values, e.g.::

      start,end,label
      2026-12-27T10:00:00,2026-12-27T13:00:00,feeder A shutdown

* **JSON** — either a list of objects ``[{"start": "...", "end": "...", "label": "..."}]``
  or a list of pairs ``[["2026-12-27T10:00:00", "2026-12-27T13:00:00"]]``.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class OutageWindow:
    start: datetime
    end: datetime
    label: str = ""

    def overlaps(self, start: datetime, end: datetime) -> bool:
        return self.start < end and start < self.end


def _parse_dt(value: str) -> datetime:
    text = value.strip()
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"not an ISO 8601 datetime: {value!r}") from exc
    return dt.replace(tzinfo=None)  # local wall-clock; awareness stripped by design


def _window(start: str, end: str, label: str = "") -> OutageWindow:
    s, e = _parse_dt(start), _parse_dt(end)
    if e <= s:
        raise ValueError(f"outage end must be after start: {start!r} → {end!r}")
    return OutageWindow(start=s, end=e, label=label)


def load_outages(path: str | Path) -> list[OutageWindow]:
    """Load outage windows from a ``.csv`` or ``.json`` file."""
    p = Path(path)
    text = p.read_text(encoding="utf-8-sig")
    suffix = p.suffix.lower()
    if suffix == ".csv":
        return _parse_csv(text)
    if suffix == ".json":
        return _parse_json(text)
    raise ValueError(f"unsupported load-shedding file type: {suffix!r} (use .csv or .json)")


def _parse_csv(text: str) -> list[OutageWindow]:
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        return []
    missing = {"start", "end"} - set(rows[0])
    if missing:
        raise ValueError(f"load-shedding CSV missing required column(s): {sorted(missing)}")
    return [_window(r["start"], r["end"], (r.get("label") or "").strip()) for r in rows]


def _parse_json(text: str) -> list[OutageWindow]:
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError("load-shedding JSON must be a list")
    windows: list[OutageWindow] = []
    for i, item in enumerate(data):
        if isinstance(item, dict):
            try:
                windows.append(_window(str(item["start"]), str(item["end"]), str(item.get("label", ""))))
            except KeyError as exc:
                raise ValueError(f"outage #{i} missing key {exc}") from exc
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            windows.append(_window(str(item[0]), str(item[1])))
        else:
            raise ValueError(f"unrecognised outage entry at index {i}: {item!r}")
    return windows


def overlapping_outages(
    outages: list[OutageWindow], start: datetime, end: datetime
) -> list[OutageWindow]:
    naive_start, naive_end = start.replace(tzinfo=None), end.replace(tzinfo=None)
    return [o for o in outages if o.overlaps(naive_start, naive_end)]
