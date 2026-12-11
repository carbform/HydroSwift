"""WRIS readings must carry the variable that was asked for, never a default."""

import json
from unittest.mock import MagicMock

import pandas as pd
import pytest

import hydroswift as hs
from hydroswift.core import engine
from hydroswift.core.analysis import resample
from hydroswift.core.tidy import TIDY_COLUMNS, WRIS_DATASETS, tidy_wris
from hydroswift.sources.wris_api import VARIABLE_ENDPOINTS, normalize_wris_variable
from hydroswift.gui import model


def raw(**extra):
    return pd.DataFrame({"stationCode": ["A"], "dataTime": ["2024-01-01"], "dataValue": [1.0], **extra})


def test_every_dataset_name_resolves_to_itself():
    for endpoint in set(VARIABLE_ENDPOINTS.values()):
        assert normalize_wris_variable(endpoint) == endpoint
        assert endpoint in WRIS_DATASETS
    assert normalize_wris_variable("ground water") == "Ground Water Level"


@pytest.mark.parametrize("query", ["wind speed", "wind_speed", "evaporation", "pan evaporation"])
def test_quantities_wris_does_not_have_are_not_swapped_for_others(query):
    assert normalize_wris_variable(query) is None
    rows, status = engine.WrisAdapter().search(query, "Kadapa")
    assert rows == [] and "does not serve" in status.note


@pytest.mark.parametrize("dataset, variable", sorted(WRIS_DATASETS.items()))
def test_file_name_gives_the_variable_whatever_the_station_is_called(dataset, variable):
    name = f"output/wris/Rain_State/A_{engine._slug(dataset)}_20240101_20240102.csv"
    out, why = tidy_wris(raw(), name, "Rainpur Reservoir Gauge")
    assert why is None and out["variable"].tolist() == [variable]


def test_an_unknown_file_is_reported_not_called_water_level():
    out, why = tidy_wris(raw(), "f.csv", "Station")
    assert out is None and "not known" in why


def saved_item(path, **extra):
    return {"source": "WRIS", "id": "A", "title": "S", "status": "saved", "path": str(path),
            "req_start": None, "req_end": None, "complete": True,
            "endpoint": "https://indiawris.gov.in/Dataset/Ground Water Level", **extra}


def test_old_groundwater_files_are_neither_loaded_nor_reused(tmp_path):
    data = tmp_path / "A_Ground_Water_Level.csv"
    raw().to_csv(data, index=False)
    (tmp_path / "manifest.json").write_text(json.dumps({"created": "2026-01-01", "items": [saved_item(data)]}))

    tidy = hs.load(tmp_path)
    assert tidy.empty and "river water level" in tidy.attrs["unmapped"][0]["reason"]
    items, notes = model.saved_items(tmp_path)
    assert items.empty and any("groundwater" in n for n in notes)
    assert engine._find_prior(tmp_path, ("WRIS", "A"), None, None, "Ground Water Level") is None


def test_resume_does_not_hand_one_variable_s_file_to_another(tmp_path):
    data = tmp_path / "A_RainFall.csv"
    raw().to_csv(data, index=False)
    item = saved_item(data, dataset="RainFall", windowed=True)
    (tmp_path / "manifest.json").write_text(json.dumps({"items": [item]}))

    assert engine._find_prior(tmp_path, ("WRIS", "A"), None, None, "River Water Level") is None
    assert engine._find_prior(tmp_path, ("WRIS", "A"), None, None, "RainFall")["path"] == str(data)


def test_groundwater_download_asks_wris_for_groundwater(tmp_path, monkeypatch):
    from hydroswift.sources.wris_api import WrisClient

    client = WrisClient()
    reply = MagicMock(status_code=200)
    reply.json.return_value = {"statusCode": 200, "data": []}
    asked = []
    monkeypatch.setattr(client.session, "post", lambda url, **kw: asked.append(url) or reply)
    client.fetch_admin("Ground Water Level", "s", "d", "2024-01-01", "2024-01-02")
    assert asked[0].endswith("/Dataset/Ground Water Level")


def test_wind_direction_is_averaged_around_the_circle():
    data = pd.DataFrame({c: None for c in TIDY_COLUMNS}, index=[0, 1])
    data = data.assign(time=pd.to_datetime(["2024-01-01 01:00", "2024-01-01 02:00"]), value=[350.0, 10.0],
                       variable="wind_direction", unit="deg", station_id="A", station_name="S",
                       source="WRIS", method="observed")
    assert resample(data, "daily")["value"].tolist() == [0.0]


def test_a_wind_direction_description_is_not_read_as_speed():
    out, why = tidy_wris(raw(description=["Wind Direction"]), "f.csv", "Station")
    assert why is None and out["variable"].tolist() == ["wind_direction"]


def test_sediment_and_wind_direction_as_india_wris_sends_them():
    # shapes of live replies (Coimbatore and Pune, July 2023)
    from hydroswift.core.tidy import tidy_wris
    for dataset, row, variable, unit in [
            ("Suspended Sediment ", {"datatypeCode": "SDT", "description": "MANUAL - Sediment Total",
                                     "dataValue": 0.0251, "unit": "g/L"}, "sediment", "g/l"),
            ("Wind Direction", {"datatypeCode": "MW2", "description": "MANUAL-Wind Direction (16 pts.Numeric)",
                                "dataValue": 90.0, "unit": "degree"}, "wind_direction", "deg")]:
        raw = pd.DataFrame([{**row, "dataTime": "2023-07-06T08:00:00", "stationCode": "X", "stationName": "S"}])
        out, why = tidy_wris(raw, "X.csv", dataset)
        assert why is None and (out["variable"].iloc[0], out["unit"].iloc[0]) == (variable, unit)
