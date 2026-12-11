"""NWDP water quality and sediment files become one tidy variable per parameter."""

import pandas as pd

from hydroswift.core.tidy import TIDY_COLUMNS, tidy_nwdp, variable_label

TITLE = "Surface Water Quality Chemical Parameters CWC Kerala (2021 - 2025) Manual"


def _file(**params):
    base = {"_id": [1, 2], "SlNo": [1, 2], "Station": ["ARANGALI", "ARANGALI"], "Agency": ["CWC"] * 2,
            "State LGD Code": [32, 32], "State": ["Kerala"] * 2, "District LGD Code": [566, 566],
            "District": ["THRISSUR"] * 2, "River": ["Periyar"] * 2, "Latitude": [10.2, 10.2],
            "Longitude": [76.2, 76.2], "Data Acquisition Time": ["09-01-2021 10:00", "11-02-2021 10:00"]}
    return pd.DataFrame({**base, **params})


def test_each_parameter_becomes_a_variable_with_its_unit():
    df = _file(**{"Chloride (mg/L)": [12.0, None], "Potential of Hydrogen (pH)": [7.1, 6.9],
                  "Nitrate N (mgN/L)": [0.2, 0.3], "Colour": ["clear", "clear"]})
    out, why = tidy_nwdp(df, TITLE, "f.csv")
    assert why is None and list(out.columns) == TIDY_COLUMNS
    units = out.groupby("variable")["unit"].first().to_dict()
    assert units == {"wq_chloride": "mg/L", "wq_ph": "pH", "wq_nitrate_n": "mgN/L"}
    assert len(out[out["variable"] == "wq_chloride"]) == 1  # an empty cell is no sample
    assert set(out["station_id"]) == {"ARANGALI, Thrissur"} and out["lat"].iloc[0] == 10.2
    assert set(out["flag"]) == {"sample: surface water"} and set(out["method"]) == {"observed"}
    assert out["time"].min() == pd.Timestamp("2021-01-09 10:00")


def test_suspended_sediment_uses_the_sediment_variable():
    df = _file(**{"Manual Daily Suspended Sediments (g/L)": [0.01, 0.02]})
    out, _ = tidy_nwdp(df, "Suspended Sediments CWC Kerala (1961 - 2025) Manual Daily", "f.csv")
    assert set(out["variable"]) == {"sediment"} and set(out["unit"]) == {"g/l"}


def test_conductivity_written_as_ms_per_cm_is_flagged_not_converted():
    df = _file(**{"Electric Conductivity (mS/cm)": [52.0, 61.0]})
    out, _ = tidy_nwdp(df, TITLE, "f.csv")
    assert set(out["unit"]) == {"mS/cm"} and out["value"].tolist() == [52.0, 61.0]
    assert "look like uS/cm" in out["flag"].iloc[0]
    cgwb = _file(**{"Electric Conductivity (I 1/4 S/cm)": [248.0, 119.0]})
    assert set(tidy_nwdp(cgwb, TITLE, "f.csv")[0]["unit"]) == {"uS/cm"}  # how CGWB files spell µS/cm


def test_a_file_without_numbers_is_reported_not_guessed():
    out, why = tidy_nwdp(_file(**{"Temperature (AoC)": [None, None]}), TITLE, "f.csv")
    assert out is None and "no water quality parameter" in why


def test_labels():
    assert variable_label("wq_ph") == "pH"
    assert variable_label("wq_total_dissolved_solids") == "Total dissolved solids"
    assert variable_label("sediment") == "Suspended sediment"
    assert variable_label("groundwater_level") == "Groundwater level"
