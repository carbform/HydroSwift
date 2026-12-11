"""A search asks for a kind of data; every source must answer with that kind only."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

import hydroswift as hs
from hydroswift.core import analysis, engine
from hydroswift.core.categories import (STANDARD_VARIABLES, data_category, in_category,
                                        parse_category)
from hydroswift.core.tidy import infer_variable, tidy_nwdp, wrong_groundwater_file
from hydroswift.gui import model

# every NWDP dataset title, as listed by the portal on 2026-11-29
TITLES = json.loads((Path(__file__).parent / "fixtures" / "nwdp_titles.json").read_text())


def titles(category):
    return [t for t in TITLES if in_category(t, category)]


def test_water_quality_is_only_water_quality():
    found = titles("water_quality")
    assert 10 <= len(found) <= 20
    assert all("quality" in t.lower() or "sediment" in t.lower() for t in found)
    assert "Graund Water Quality Manual half Yearly Tamil Nadu" in found


def test_a_department_name_does_not_make_data_groundwater():
    title = "River Water Level (Telemetry - Hourly), Andhra Pradesh Ground Water Department"
    assert data_category(title) == "water_level"
    assert infer_variable(title) == "water_level"
    for t in titles("groundwater"):
        assert "level" in t.lower() or t.lower().startswith("ground water"), t
    for t in TITLES:
        if infer_variable(t) == "groundwater_level":
            assert data_category(t) in ("groundwater", "water_quality"), t


def test_categories_do_not_leak_into_each_other():
    assert not any("ground water level" in t.lower() for t in titles("water_level"))
    assert all("reservoir" not in t.lower() for t in titles("discharge"))
    assert "Water Level and Discharge, Scada (Hourly) , Andhra Pradeh" in titles("water_level")
    assert data_category("DAM") == data_category("River Network") == "other"


def test_every_dropdown_label_and_common_word_is_understood():
    for label in STANDARD_VARIABLES[1:-1]:
        assert parse_category(label), label
    assert parse_category("Water level") == "water_level"
    assert parse_category("Groundwater level") == "groundwater"
    assert parse_category("sediment") is None


class FakeNwdp:
    SEARCH_API = BASE = "x"
    last_search = None

    def __init__(self):
        self.asked = []

    def search_datasets(self, query=None, org=None):
        self.asked.append(query)
        return [{"dataset_title": t, "resource_name": t, "resource_id": str(i)} for i, t in enumerate(TITLES)]


@pytest.mark.parametrize("query", ["Water quality data", "water quality", "River data", "Groundwater data"])
def test_nwdp_results_all_belong_to_the_category(query, monkeypatch):
    fake = FakeNwdp()
    monkeypatch.setattr(engine.NwdpAdapter, "client_factory", staticmethod(lambda: fake))
    rows, status = engine.NwdpAdapter().search(query, None)
    assert fake.asked == [None]  # the portal's any-word search is not used
    assert rows and all(in_category(r["Title"], parse_category(query)) for r in rows)
    assert status.dropped["other_data"] == len(TITLES) - len(rows)


def test_a_free_keyword_needs_every_word(monkeypatch):
    monkeypatch.setattr(engine.NwdpAdapter, "client_factory", staticmethod(FakeNwdp))
    rows, _ = engine.NwdpAdapter().search("sunshine duration", None)
    assert rows and all("sunshine duration" in r["Title"].lower() for r in rows)


@pytest.mark.parametrize("query", ["Water quality data", "Weather data", "ground water quality"])
def test_wris_and_cwc_list_nothing_they_do_not_have(query):
    for adapter in (engine.WrisAdapter(), engine.CwcAdapter(), engine.RsmsAdapter()):
        assert adapter.search(query, "Kadapa")[0] == []


def test_cwc_does_not_answer_a_groundwater_search():
    assert engine.CwcAdapter().search("Groundwater data", "Kadapa")[0] == []


def test_river_data_asks_wris_for_level_and_discharge():
    rows, _ = engine.WrisAdapter().search("River data", "Cuddapah")
    assert {r["Variable"] for r in rows} == {"River Water Level", "River Water Discharge"}


def test_wris_groundwater_is_listed_by_district():
    # India-WRIS answers Cuddapah only as Kadapa: one entry, found by either name
    for name in ("Cuddapah", "Kadapa"):
        rows, status = engine.WrisAdapter().search("Groundwater data", name)
        assert [r["ID"] for r in rows] == ["CGWB:Andhra Pradesh/Kadapa"], name
    assert rows[0]["Title"].startswith("Kadapa district: ") and rows[0]["Title"].endswith("CGWB wells")
    assert rows[0]["_district"] == "Kadapa" and rows[0]["lat"] and "district" in status.note
    found = hs.search("groundwater", sources=["WRIS"], basin="Pennar")
    assert {"Anantapur district", "Kadapa district"} <= {t.split(":")[0] for t in found["Title"]}
    assert found["Title"].str.contains("CGWB well").all()


def test_wris_groundwater_lists_districts_without_a_cwc_station():
    kerala = hs.search("groundwater", sources=["WRIS"], state="Kerala")
    assert len(kerala) >= 14 and kerala["lat"].notna().all()
    kashmir = hs.search("groundwater", sources=["WRIS"], state="Jammu and Kashmir")
    assert len(kashmir) and (kashmir["_state"] == "Jammu & Kashmir").all()  # the spelling WRIS answers to


def wells(**kw):
    return [{"stationCode": code, "stationName": name, "dataTime": "2023-02-16T18:00:00",
             "dataValue": value, "unit": "m", "latitude": 14.7, "longitude": 78.7}
            for code, name, value in (("CGWHYD1", "Well one", -7.9), ("CGWHYD2", "Well two", -3.1))]


def test_groundwater_download_asks_cgwb_and_keeps_every_well(tmp_path, monkeypatch):
    client = MagicMock()
    client.fetch_admin.side_effect = wells
    client.last_fetch = {"complete": True}
    monkeypatch.setattr(engine.WrisAdapter, "client_factory", staticmethod(lambda: client))
    table = hs.search("groundwater", location="Cuddapah", sources=["WRIS"])

    out = hs.fetch(table, output_dir=str(tmp_path), start_date="2023-01-01", end_date="2023-12-31")

    asked = client.fetch_admin.call_args.kwargs
    assert asked["agency_name"] == "CGWB" and asked["district_name"] == "Kadapa"
    items, notes = model.saved_items(tmp_path)
    assert len(items) == 1 and not notes
    assert not wrong_groundwater_file(items.iloc[0].to_dict())
    assert "Kadapa" in Path(items["path"].iloc[0]).name
    data, _ = model.load_saved(items)
    assert sorted(data["station_name"].unique()) == ["Well one", "Well two"]
    assert set(data["variable"]) == {"groundwater_level"}
    assert sorted(data["value"]) == [-7.9, -3.1]  # as reported, sign unchanged


def test_river_stations_still_use_the_default_agency(tmp_path, monkeypatch):
    client = MagicMock()
    client.fetch_admin.return_value = []
    client.last_fetch = {"complete": True}
    monkeypatch.setattr(engine.WrisAdapter, "client_factory", staticmethod(lambda: client))
    table = hs.search("water level", location="Cuddapah", sources=["WRIS"])
    hs.fetch(table.head(1), output_dir=str(tmp_path), start_date="2023-01-01", end_date="2023-01-31")
    assert "agency_name" not in client.fetch_admin.call_args.kwargs


def test_level_and_discharge_of_one_station_stay_two_entries(tmp_path, monkeypatch):
    client = MagicMock()
    client.last_fetch = {"complete": True}
    monkeypatch.setattr(engine.WrisAdapter, "client_factory", staticmethod(lambda: client))
    table = hs.search("river data", location="Cuddapah", sources=["WRIS"])
    assert not table.duplicated(["Source", "ID"]).any()

    discharge = table[table["Variable"] == "River Water Discharge"].head(1)
    code = discharge["ID"].iloc[0].split(":")[0]
    client.fetch_admin.return_value = [{"stationCode": code, "dataTime": "2023-01-02", "dataValue": 5.0}]
    picked = model.pick_rows(table, set(model.row_keys(discharge)))
    assert picked["Variable"].tolist() == ["River Water Discharge"]
    hs.fetch(picked, output_dir=str(tmp_path), start_date="2023-01-01", end_date="2023-01-31")
    assert client.fetch_admin.call_count == 1
    assert client.fetch_admin.call_args.kwargs["variable"] == "River Water Discharge"
    items, _ = model.saved_items(tmp_path)
    assert Path(items["path"].iloc[0]).name.startswith(f"{engine._slug(code)}_River_Water_Discharge")

    # the station code alone still finds every entry of that station
    assert len(hs.search("river data", sources=["WRIS"], ids=[code])) == 2
    # a search for one dataset keeps the plain station code as the ID
    assert code in set(hs.search("discharge", location="Cuddapah", sources=["WRIS"])["ID"])


def test_water_quality_files_are_not_read_as_groundwater():
    frame = pd.DataFrame({"Data Acquisition Time": ["01-01-2023 10:00"], "Station": ["A"],
                          "Water Temperature (degC)": [24.0]})
    out, why = tidy_nwdp(frame, "Ground Water Quality (Manual - Chemical Parameters), CGWB", "f.csv")
    assert why is None and set(out["variable"]) == {"wq_water_temperature"}  # not air temperature
    assert out["flag"].iloc[0] == "sample: groundwater"
    # resource names abbreviate it
    assert data_category("SWQ_Manual_Chemical_Parameters_CPCB_OD_1961_2020.csv") == "water_quality"


def test_wris_does_not_list_reservoir_rows_it_cannot_fetch():
    for query in ("Reservoir data", "reservoir level"):
        rows, status = engine.WrisAdapter().search(query, "Cuddapah")
        assert rows == [] and "reservoir" in status.note


def test_groundwater_sign_filter_changes_only_groundwater():
    frame = pd.DataFrame({"variable": ["groundwater_level"] * 3 + ["temperature"],
                          "value": [-8.0, 6.0, -2.0, -4.0], "source": "WRIS", "station_id": "A",
                          "station_name": "Well"})
    assert analysis.mixed_sign_stations(frame) == 1
    depth, changed, left_out = analysis.groundwater_signs(frame, "depth")
    assert depth["value"].tolist() == [8.0, 6.0, 2.0, -4.0] and (changed, left_out) == (2, 0)
    assert analysis.mixed_sign_stations(depth) == 0
    positive, _, left_out = analysis.groundwater_signs(frame, "positive")
    assert positive["value"].tolist() == [6.0, -4.0] and left_out == 2
    negative, _, left_out = analysis.groundwater_signs(frame, "negative")
    assert negative["value"].tolist() == [-8.0, -2.0, -4.0] and left_out == 1
    assert analysis.groundwater_signs(frame)[0]["value"].tolist() == frame["value"].tolist()
    assert frame["value"].tolist() == [-8.0, 6.0, -2.0, -4.0]  # the loaded data is not altered


def test_district_list_merges_case_and_ignores_misplaced_wells():
    from hydroswift.sources.wris_api.districts import build_table
    wells = pd.DataFrame({
        "state_name": ["Kerala"] * 5 + ["Andhra Pradesh"] * 4,
        "district_name": ["Ernakulam", "ERNAKULAM", "Ernakulam", "ernakulam", "Ernakulam",
                          "Anantapur", "Anantapur", "Anantapur", "Anantapur"],
        "lat": [10.0, 10.1, 9.9, 10.05, 10.0, 14.3, 14.4, 14.5, 21.0],
        "long": [76.4, 76.5, 76.3, 76.45, 76.4, 77.6, 77.7, 77.5, 76.0]})
    table = build_table(wells).set_index("district")
    assert table.loc["Ernakulam", "wells"] == 5 and len(table) == 2
    assert table.loc["Anantapur", "wells"] == 4 and table.loc["Anantapur", "lat"] < 15  # the 21°N well is left out
    assert "Pennar" in table.loc["Anantapur", "basins"] and "Tapi" not in table.loc["Anantapur", "basins"]


@pytest.mark.parametrize("name, basin", [("Pennar", "Pennar"), ("Mahanadi", "Mahanadi"),
                                         ("pennar", "Pennar"), ("Brahamaputra", "Brahmaputra")])
def test_basin_names_match_exactly_before_partly(name, basin):
    from hydroswift.core.boundaries import canonical_basin
    assert canonical_basin(name) == basin
