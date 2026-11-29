"""Loading earlier downloads into the dashboard."""

import json

import pandas as pd

from hydroswift.gui import model


def write_run(folder, name, created, items, output_dir="output"):
    doc = {"created": created, "options": {"output_dir": output_dir}, "items": items}
    (folder / name).write_text(json.dumps(doc))


def cwc_file(folder, name, times, value):
    path = folder / "cwc" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"station_code": "X1", "station_name": "Kudlur", "time": times,
                  "wse": value}).to_csv(path, index=False)
    return f"output/cwc/{name}"


def item(path, source="CWC", status="saved", complete=True, start="2020-01-01", end="2020-12-31"):
    return {"source": source, "id": "X1", "title": "Kudlur", "status": status, "path": path,
            "records": 2, "req_start": start, "req_end": end, "complete": complete}


def test_all_manifests_are_read_and_paths_do_not_depend_on_the_working_directory(tmp_path, monkeypatch):
    folder = tmp_path / "moved"
    folder.mkdir()
    a = cwc_file(folder, "a.csv", ["2020-01-01T00:00"], 1.0)
    b = cwc_file(folder, "b.csv", ["2021-01-01T00:00"], 2.0)
    write_run(folder, "manifest.json", "2026-01-01", [item(a)])
    write_run(folder, "manifest_2.json", "2026-01-02", [item(b), item(a, status="skipped"),
                                                         item("output/cwc/gone.csv")])
    monkeypatch.chdir(tmp_path)  # "output/cwc/..." does not exist from here

    items, notes = model.saved_items(folder)

    assert sorted(items["path"]) == [str(folder / "cwc" / "a.csv"), str(folder / "cwc" / "b.csv")]
    # a.csv keeps the run that wrote it, not the later run that only reused it
    assert items.set_index("path").loc[str(folder / "cwc" / "a.csv"), "downloaded"] == "2026-01-01"
    assert any("no longer there" in n for n in notes)


def test_older_wris_files_without_a_completeness_mark_are_left_out(tmp_path):
    old = cwc_file(tmp_path, "old.csv", ["2020-01-01"], 1.0)
    partial = cwc_file(tmp_path, "partial.csv", ["2020-01-01"], 1.0)
    write_run(tmp_path, "manifest.json", "2026-01-01",
              [item(old, source="WRIS", complete=None), item(partial, source="WRIS", complete=False)])

    items, notes = model.saved_items(tmp_path)

    assert list(items["path"]) == [str(tmp_path / "cwc" / "partial.csv")]
    assert any("older version" in n for n in notes)


def test_overlapping_files_keep_the_newer_reading_but_not_repeats_inside_one_file(tmp_path):
    first = cwc_file(tmp_path, "first.csv", ["2020-01-01T00:00", "2020-01-02T00:00"], 1.0)
    # the newer file repeats one date, and holds a repeat of its own
    second = cwc_file(tmp_path, "second.csv",
                      ["2020-01-02T00:00", "2020-01-03T00:00", "2020-01-03T00:00"], 9.0)
    write_run(tmp_path, "manifest.json", "2026-01-01", [item(first)])
    write_run(tmp_path, "manifest_2.json", "2026-01-02", [item(second)])
    items, _ = model.saved_items(tmp_path)

    tidy, dropped = model.load_saved(items)

    assert dropped == 1
    assert len(tidy) == 4
    assert tidy.loc[tidy["time"].astype(str).str.startswith("2020-01-02"), "value"].tolist() == [9.0]


def test_folder_without_manifests_says_what_to_pick(tmp_path):
    items, notes = model.saved_items(tmp_path)
    assert items.empty and "manifest" in notes[-1]
    assert model.saved_items(tmp_path / "nowhere")[0].empty


def test_period_is_shared_only_when_every_file_asked_for_the_same_dates():
    same = pd.DataFrame({"req_start": ["2020-01-01"] * 2, "req_end": ["2024-12-31"] * 2})
    mixed = pd.DataFrame({"req_start": ["2020-01-01", "2024-01-01"], "req_end": ["2024-12-31"] * 2})
    unbounded = pd.DataFrame({"req_start": [None], "req_end": [None]})
    assert model.shared_period(same) == ("2020-01-01", "2024-12-31")
    assert model.shared_period(mixed) is None and model.shared_period(unbounded) is None
    assert model.period_label("2020-01-01", "2024-12-31") == "2020 to 2024"
    assert model.period_label("2020-03-01", "2020-06-30") == "2020-03-01 to 2020-06-30"
    assert model.period_label(None, None) == "all"


def test_nwdp_location_comes_from_the_title_not_the_organisation():
    def place(title, organisation, source="NWDP"):
        return model.place_text({"Source": source, "Title": title, "Provider": organisation, "Location": organisation})

    assert place("Rainfall CWC Chhattisgarh (1991 - 2020) Telemetry Hourly", "CWC") == "Chhattisgarh"
    assert place("Wind Speed Goa Goa (1970 - 2025) Telemetry Hourly", "Goa SW GW") == "Goa"
    assert place("River Water Level Kerala_SW West flowing rivers from Tapi to Tadri (2021 - 2025)",
                 "Kerala SW") == "West flowing rivers from Tapi to Tadri"
    assert place("Karnataka Manual Hydrometeorology Monthly 2001 - 2020", "Karnataka SW SF") == "Karnataka"
    assert place("Rainfall DistrictWise Daily IMD", "IMD") == ""
    assert place("Rainfall B B M Board, Chandigarh (2021 - 2025)", "B B M Board, Chandigarh") == ""
    assert place("Lalgarh", "Ganga, West Bengal", source="CWC") == "Ganga, West Bengal"
