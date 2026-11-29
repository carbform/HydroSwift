"""NWDP downloads: dates with clock times, the date window and the row limit."""

import pandas as pd

from hydroswift.core.engine import FetchOptions, NwdpAdapter
from hydroswift.sources.nwdp import NwdpClient
from hydroswift.sources.nwdp.helpers import parse_nwdp_dates

ROW = {"Source": "NWDP", "ID": "r1", "Title": "Rainfall", "_org_id": "org"}


def client_for(rows, monkeypatch, page=2):
    """A real client whose pages come from a list, *page* rows at a time."""
    client = NwdpClient()
    monkeypatch.setattr(client, "_page", lambda p: {"total": len(rows),
                                                     "records": rows[p["offset"]:p["offset"] + page]})
    original = client.fetch_records
    monkeypatch.setattr(client, "fetch_records", lambda *a, **k: original(*a, limit=page, **k))
    monkeypatch.setattr(NwdpAdapter, "client_factory", staticmethod(lambda: client))
    return client


def readings(*times):
    return [{"Data Acquisition Time": t, "Rainfall (mm)": "1"} for t in times]


def fetch(tmp_path, **kw):
    return NwdpAdapter().fetch(ROW, FetchOptions(output_dir=str(tmp_path), **kw))


def test_day_first_dates_with_a_clock_time_are_read_day_first():
    got = parse_nwdp_dates(pd.Series(["05-07-2025 11:00", "01-05-2002", "05-07-2025 11:00:30",
                                      "2023-12-18 21:00:00"]))
    assert got.tolist() == [pd.Timestamp("2025-07-05 11:00"), pd.Timestamp("2002-05-01"),
                            pd.Timestamp("2025-07-05 11:00:30"), pd.Timestamp("2023-12-18 21:00")]


def test_rows_in_range_are_found_after_pages_outside_it(tmp_path, monkeypatch):
    rows = readings("01-01-2026 00:00", "02-01-2026 00:00", "03-01-2026 00:00",
                    "31-12-2024 23:00", "01-01-2025 00:00")
    client_for(rows, monkeypatch)
    # a limit smaller than the rows to be read: it counts rows kept, not rows read
    rec = fetch(tmp_path, start_date="2020-01-01", end_date="2024-12-31", max_records=2)
    assert (rec.status, rec.records, rec.complete) == ("saved", 1, True)  # the last day counts in full


def test_reaching_the_limit_marks_the_item_incomplete(tmp_path, monkeypatch):
    client_for(readings(*[f"0{d}-01-2024 10:00" for d in range(1, 8)]), monkeypatch)
    rec = fetch(tmp_path, start_date="2024-01-01", end_date="2024-12-31", max_records=3)
    assert (rec.status, rec.records, rec.complete) == ("saved", 3, False)
    assert "limit" in rec.error


def test_a_really_empty_range_says_what_the_dataset_covers(tmp_path, monkeypatch):
    client_for(readings("05-07-2025 11:00", "18-09-2025 14:00"), monkeypatch)
    rec = fetch(tmp_path, start_date="2020-01-01", end_date="2024-12-31")
    assert (rec.status, rec.complete) == ("empty", True)
    assert "2025-07-05 to 2025-09-18" in rec.error


def test_unreadable_dates_are_an_error_not_an_empty_result(tmp_path, monkeypatch):
    client_for(readings("July 5th", "July 6th"), monkeypatch)
    rec = fetch(tmp_path, start_date="2020-01-01", end_date="2024-12-31")
    assert (rec.status, rec.complete) == ("error", False)
    assert "could not be read" in rec.error
