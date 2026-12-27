from datetime import datetime

import pytest

from greencompute_pk.scheduler.loadshedding import (
    load_outages,
    overlapping_outages,
)


def test_csv_parsing(tmp_path):
    f = tmp_path / "outages.csv"
    f.write_text(
        "start,end,label\n"
        "2026-12-27T10:00:00,2026-12-27T13:00:00,feeder A\n"
        "2026-12-28T02:00:00,2026-12-28T04:30:00,\n",
        encoding="utf-8",
    )
    outages = load_outages(f)
    assert len(outages) == 2
    assert outages[0].label == "feeder A"
    assert outages[0].start == datetime(2026, 12, 27, 10, 0)


def test_json_objects_and_pairs(tmp_path):
    f = tmp_path / "outages.json"
    f.write_text(
        '[{"start": "2026-12-27T10:00:00", "end": "2026-12-27T13:00:00", "label": "maint"},'
        ' ["2026-12-28T02:00:00", "2026-12-28T04:00:00"]]',
        encoding="utf-8",
    )
    outages = load_outages(f)
    assert len(outages) == 2
    assert outages[0].label == "maint"
    assert outages[1].label == ""


def test_csv_missing_columns(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text("start,label\n2026-12-27T10:00:00,x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing"):
        load_outages(f)


def test_reversed_window_rejected(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text('[{"start": "2026-12-27T13:00:00", "end": "2026-12-27T10:00:00"}]', encoding="utf-8")
    with pytest.raises(ValueError, match="after start"):
        load_outages(f)


def test_unsupported_extension(tmp_path):
    f = tmp_path / "outages.txt"
    f.write_text("nope", encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported"):
        load_outages(f)


def test_overlap_detection(tmp_path):
    f = tmp_path / "o.json"
    f.write_text('[{"start": "2026-12-27T10:00:00", "end": "2026-12-27T12:00:00", "label": "A"}]',
                 encoding="utf-8")
    outages = load_outages(f)
    hit = overlapping_outages(outages, datetime(2026, 12, 27, 11, 0), datetime(2026, 12, 27, 13, 0))
    miss = overlapping_outages(outages, datetime(2026, 12, 27, 12, 0), datetime(2026, 12, 27, 13, 0))
    assert [o.label for o in hit] == ["A"]
    assert miss == []


def test_aware_datetimes_are_stripped_to_wallclock(tmp_path):
    f = tmp_path / "aware.json"
    f.write_text('[{"start": "2026-12-27T10:00:00+05:00", "end": "2026-12-27T11:00:00+05:00"}]',
                 encoding="utf-8")
    outages = load_outages(f)
    assert outages[0].start.tzinfo is None
