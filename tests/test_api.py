"""Tests for parsing API rows."""

from datetime import UTC, datetime

import pytest

from custom_components.rhythm_energy.api import parse_reads

from .conftest import make_row, make_rows


def test_times_are_central() -> None:
    reads = parse_reads([make_row("2026-01-15T00:00:00", "2.00")])
    assert reads[0].start == datetime(2026, 1, 15, 6, tzinfo=UTC)
    assert reads[0].cost == pytest.approx(0.2)


def test_dst_end_splits_merged_hour() -> None:
    rows = make_rows("2026-11-01T00:00:00", 1)
    rows[1]["consumption_kwh"] = "3.00"
    reads = parse_reads(rows)
    assert len(reads) == 25
    assert [read.consumption for read in reads[:4]] == [1, 1.5, 1.5, 1]
    assert [read.start.hour for read in reads[:4]] == [5, 6, 7, 8]


def test_dst_start_drops_skipped_hour() -> None:
    rows = make_rows("2026-03-08T00:00:00", 1)
    rows[2]["consumption_kwh"] = "0.00"
    reads = parse_reads(rows)
    assert len(reads) == 23
    assert sum(read.consumption for read in reads) == 23
