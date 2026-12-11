"""Standard variable vocabulary and the tidy long-format loader.

``load(run)`` returns one long table for every source:

    time, value, variable, unit, station_id, station_name, source,
    lat, lon, method, flag, file

* ``variable`` is one of ``VARIABLES`` (the same names the catalog offers),
  or ``wq_<parameter>`` for a water quality parameter (``wq_chloride``,
  ``wq_ph`` ...); ``variable_label`` names either. ``unit`` is normalised
  (mm, m, m3/s, degC, %, km/h, W/m2, hPa, BCM, mg/L, uS/cm).
* ``method`` is "observed" unless the value is derived (e.g. rating-curve
  discharge). ``flag`` carries caveats such as "unit not stated".
* Groundwater levels are returned **as the provider reports them**; providers
  differ on depth-below-ground vs. elevation, so the flag says so.
* A file that does not fit the schema is *not guessed at*: it is reported in
  ``tidy.attrs['unmapped']`` with the reason.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import pandas as pd

from hydroswift.core.categories import data_category

# token inside ``flag``: the reading equals the station's gauge zero (dry gauge or no reading)
GAUGE_ZERO_FLAG = "qc:gauge_zero"

TIDY_COLUMNS = ["time", "value", "variable", "unit", "station_id", "station_name",
                "source", "lat", "lon", "method", "flag", "file"]

# canonical name -> (default unit, human label)
VARIABLES = {
    "rainfall": ("mm", "Rainfall"),
    "water_level": ("m", "River / surface water level"),
    "gauge_height": ("m", "Staff gauge reading above local zero (not sea level)"),
    "discharge": ("m3/s", "River discharge"),
    "groundwater_level": ("m", "Groundwater level"),
    "reservoir_level": ("m", "Reservoir water level"),
    "reservoir_storage": ("BCM", "Reservoir live storage"),
    "temperature": ("degC", "Air temperature"),
    "humidity": ("%", "Relative humidity"),
    "wind_speed": ("km/h", "Wind speed"),
    "solar_radiation": ("W/m2", "Solar radiation"),
    "atm_pressure": ("hPa", "Atmospheric pressure"),
    "evaporation": ("mm", "Pan evaporation"),
    "evapotranspiration": ("mm", "Evapotranspiration"),
    "soil_moisture": ("%", "Soil moisture"),
    "snowfall": ("mm", "Snowfall"),
    "sediment": ("g/l", "Suspended sediment"),
    "wind_direction": ("deg", "Wind direction (degrees)"),
}

# Ordered: first hit wins. Matched against "<title> | <value column name>".
_VAR_PATTERNS = [
    ("rainfall", r"rain"),
    # not "ground water" alone: many publishers are called "... Ground Water Department"
    ("groundwater_level", r"ground\s*water\s*level|^ground\s*water\b|well water level"),
    ("reservoir_level", r"reservoir"),
    ("discharge", r"discharge"),
    ("water_level", r"water\s*level|stage|gauge"),
    ("evaporation", r"evaporation"),
    ("humidity", r"humidity"),
    ("wind_direction", r"wind\s*dir"),
    ("wind_speed", r"wind"),
    ("solar_radiation", r"solar|radiation|rediation"),
    ("atm_pressure", r"pressure"),
    ("temperature", r"temp"),
]

_UNIT_MAP = {
    "mm": "mm", "meter": "m", "metre": "m", "m": "m", "cdeg": "degC", "aoc": "degC",
    "degc": "degC", "c": "degC", "%": "%", "km/hr": "km/h", "km/h": "km/h",
    "watt/m2": "W/m2", "w/m2": "W/m2", "mb": "hPa", "hpa": "hPa",
    "m3/sec": "m3/s", "m3/s": "m3/s", "cumec": "m3/s", "bcm": "BCM",
    "oc": "degC", "g/l": "g/l", "mg/l": "mg/L", "ms/cm": "mS/cm", "us/cm": "uS/cm", "µs/cm": "uS/cm",
    "i1/4s/cm": "uS/cm",  # how NWDP's CGWB files spell µS/cm
    "degree": "deg", "degrees": "deg", "deg": "deg",
    "ntu": "NTU", "mpn/100ml": "MPN/100mL", "ph": "pH", "mgn/l": "mgN/L", "mgp/l": "mgP/L",
    "mgcaco3/l": "mg/L as CaCO3", "mg/lascaco3": "mg/L as CaCO3",
}

WQ_PREFIX = "wq_"


def variable_label(variable) -> str:
    """Human name of a tidy variable, including water quality parameters."""
    text = str(variable)
    if text.startswith(WQ_PREFIX):
        rest = text[len(WQ_PREFIX):].replace("_", " ")
        return "pH" if rest == "ph" else rest[:1].upper() + rest[1:]
    if text in VARIABLES:
        return VARIABLES[text][1]
    return text.replace("_", " ").capitalize()

_TIME_NAMES = ("data acquisition time", "monitoring date", "date", "datetime", "time")
_STATION_ID = ("station code", "station_code", "location code", "station")
_STATION_NAME = ("station name", "location name", "locationname", "station", "name of station")
_NOT_VALUE = re.compile(r"normal|departure|departue|category|cumulative|weekly|monthly|code|"
                        r"lgd|slno|_id|latitude|longitude|rl_|meansea|available|area|velocity", re.I)


def _lower_map(cols):
    return {str(c).strip().lower(): c for c in cols}


def _find(cols_lower: dict, names) -> Optional[str]:
    for n in names:
        if n in cols_lower:
            return cols_lower[n]
    return None


def normalise_unit(raw: Optional[str]) -> tuple:
    """Return (unit, known). Unknown units are kept verbatim and flagged."""
    if raw is None:
        return None, False
    key = str(raw).strip().lower().replace(" ", "")
    if key in _UNIT_MAP:
        return _UNIT_MAP[key], True
    return str(raw).strip(), False


def infer_variable(*texts) -> Optional[str]:
    blob = " | ".join(str(t) for t in texts if t).lower()
    for name, pat in _VAR_PATTERNS:
        if re.search(pat, blob):
            return name
    return None


# India-WRIS dataset name -> canonical variable. Looked up exactly, never by pattern.
WRIS_DATASETS = {
    "RainFall": "rainfall", "River Water Level": "water_level", "River Water Discharge": "discharge",
    "Ground Water Level": "groundwater_level", "Reservoir": "reservoir_level",
    "Temperature": "temperature", "Relative Humidity": "humidity", "Wind Direction": "wind_direction",
    "Solar Radiation": "solar_radiation", "Atmospheric Pressure": "atm_pressure",
    "Soil Moisture": "soil_moisture", "Evapo Transpiration": "evapotranspiration",
    "Suspended Sediment ": "sediment", "SnowFall": "snowfall",
}
GROUNDWATER_REFETCH = ("saved by an older version, which fetched river water level for groundwater requests; "
                       "download it again")


def _letters(text) -> str:
    return "".join(c for c in str(text or "").lower() if c.isalpha())


def wris_variable(dataset) -> Optional[str]:
    """Canonical variable of a WRIS dataset name, or None."""
    wanted = _letters(dataset)
    return next((var for name, var in WRIS_DATASETS.items() if _letters(name) == wanted), None)


def _wris_file_dataset(file) -> Optional[str]:
    """The dataset named in a ``<station>_<dataset>[_<from>_<to>]`` file name."""
    stem = "_" + re.sub(r"[^a-z0-9]+", "_", Path(file).stem.lower()) + "_"
    found = [name for name in WRIS_DATASETS
             if "_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") + "_" in stem]
    return max(found, key=len) if found else None


def wrong_groundwater_file(item) -> bool:
    """A manifest item whose "groundwater" file really holds river water levels."""
    marked = item.get("dataset")
    return (item.get("source") == "WRIS" and str(item.get("endpoint") or "").endswith("/Ground Water Level")
            and not (isinstance(marked, str) and marked))


def _empty() -> pd.DataFrame:
    return pd.DataFrame(columns=TIDY_COLUMNS)


def _parse_time(series: pd.Series) -> pd.Series:
    from hydroswift.sources.nwdp.helpers import parse_nwdp_dates
    ts = parse_nwdp_dates(series)
    bad = ts.isna()
    if bad.any():  # e.g. '05-03-2016 14:00:00' with a clock part
        s = series.astype(str).str.strip()
        ts[bad] = pd.to_datetime(s[bad], errors="coerce", format="%d-%m-%Y %H:%M:%S")
    bad = ts.isna()
    if bad.any():
        ts[bad] = pd.to_datetime(series[bad], errors="coerce", dayfirst=False)
    return ts


_WQ_LOCATION = ("station", "agency", "state", "district", "tehsil", "block", "village", "river", "basin",
                "tributary", "subtributary", "subsubtributary", "local river")
_WQ_COLUMN = re.compile(r"^\s*(.*?)\s*\(([^()]*)\)\s*$")


def _wq_parameter(column):
    """(variable, unit as written) of a water quality column such as 'Chloride (mg/L)'."""
    m = _WQ_COLUMN.match(str(column))
    name, unit = (m.group(1), m.group(2)) if m else (str(column).strip(), None)
    if unit and unit.strip().lower() == "ph":
        return WQ_PREFIX + "ph", "pH"
    if re.search(r"sediment", name, re.I):
        return "sediment", unit
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return (WQ_PREFIX + slug if slug else None), unit


def tidy_water_quality(df: pd.DataFrame, title: str, file: str):
    """Water quality and sediment samples: one column per parameter becomes one variable each."""
    cl = _lower_map(df.columns)
    tcol = _find(cl, _TIME_NAMES)
    if tcol is None:
        return None, "no recognisable time column"
    after = list(df.columns)[list(df.columns).index(tcol) + 1:]
    params = {}
    for c in after:
        if str(c).strip().lower() in _WQ_LOCATION or _NOT_VALUE.search(str(c)):
            continue
        values = pd.to_numeric(df[c], errors="coerce")
        if values.notna().any():
            params[c] = values
    if not params:
        return None, "no water quality parameter with numbers in it"
    station = _find(cl, ("station", "station name", "location name"))
    district = _find(cl, ("district",))
    sid = df[station].astype(str).str.strip() if station else pd.Series("unknown", index=df.index)
    if district:  # well and village names repeat across districts
        sid = sid + ", " + df[district].astype(str).str.strip().str.title()
    lat, lon = _find(cl, ("latitude",)), _find(cl, ("longitude",))
    kind = "groundwater" if re.search(r"ground\s*water|\bgwq\b", str(title), re.I) else "surface water"
    time = _parse_time(df[tcol])
    frames = []
    for column, values in params.items():
        var, raw_unit = _wq_parameter(column)
        if var is None:
            continue
        unit, known = normalise_unit(raw_unit)
        flag = [f"sample: {kind}"]
        if raw_unit is None:
            flag.append("unit not stated by provider")
        elif not known:
            flag.append(f"unit '{unit}' not recognised; kept as reported")
        if var == WQ_PREFIX + "electric_conductivity" and unit == "mS/cm" and values.median() > 20:
            # fresh water is below 2 mS/cm and sea water about 50: these are µS/cm written as mS/cm
            flag.append("unit says mS/cm but the values look like uS/cm, kept as reported")
        keep = values.notna() & time.notna()
        frames.append(pd.DataFrame({
            "time": time[keep], "value": values[keep], "variable": var, "unit": unit,
            "station_id": sid[keep], "station_name": sid[keep], "source": "NWDP",
            "lat": pd.to_numeric(df.loc[keep, lat], errors="coerce") if lat else None,
            "lon": pd.to_numeric(df.loc[keep, lon], errors="coerce") if lon else None,
            "method": "observed", "flag": "; ".join(flag), "file": file,
        }))
    if not frames:
        return None, "no water quality parameter recognised"
    return pd.concat(frames, ignore_index=True)[TIDY_COLUMNS], None


def tidy_nwdp(df: pd.DataFrame, title: str, file: str):
    """Map one NWDP resource to tidy rows, or return (None, reason)."""
    if data_category(title) == "water_quality":  # water quality and sediment samples
        out, why = tidy_water_quality(df, title, file)
        return out, (f"water quality file: {why}" if why else None)
    cl = _lower_map(df.columns)
    tcol = _find(cl, _TIME_NAMES)
    if tcol is None:
        return None, "no recognisable time column"
    cands = []
    tv = infer_variable(title)
    for c in df.columns:
        if c == tcol or _NOT_VALUE.search(str(c)):
            continue
        if pd.api.types.is_numeric_dtype(df[c]) or pd.to_numeric(df[c].head(50), errors="coerce").notna().any():
            if infer_variable(str(c)) or tv:
                cands.append(c)
    named = [c for c in cands if infer_variable(str(c))]
    cands = named or cands
    with_unit = [c for c in cands if re.search(r"\(([^)]+)\)", str(c))]
    cands = with_unit or cands
    if not cands:
        return None, "no value column recognised"
    if len(cands) > 1 and not all(infer_variable(str(c)) for c in cands):
        return None, f"cannot pick value columns (candidates: {[str(c) for c in cands]})"
    cands_vars = {}
    for c in cands:
        cv = infer_variable(str(c))
        # the dataset title is more specific about *where* (reservoir, groundwater)
        var = tv if tv in ("reservoir_level", "groundwater_level") and cv in (None, "water_level", "groundwater_level") else (cv or tv)
        if var is None:
            return None, "variable not recognised from title or column name"
        if var in cands_vars.values() and len(cands) > 1:
            return None, f"two columns map to {var}: {[str(c) for c in cands]}"
        cands_vars[c] = var
    sid = _find(cl, _STATION_ID)
    sname = _find(cl, _STATION_NAME)
    lat = _find(cl, ("latitude",))
    lon = _find(cl, ("longitude",))
    time = _parse_time(df[tcol])
    frames = []
    for vcol, var in cands_vars.items():
        m = re.search(r"\(([^)]+)\)", str(vcol))
        unit, known = normalise_unit(m.group(1) if m else None)
        flag = []
        if not m:
            unit = VARIABLES[var][0]
            flag.append("unit not stated by provider; default assumed")
        elif not known:
            flag.append(f"unit '{unit}' not recognised; kept as reported")
        if var == "groundwater_level":
            flag.append("as reported by provider (depth vs elevation convention varies)")
        frames.append(pd.DataFrame({
            "time": time,
            "value": pd.to_numeric(df[vcol], errors="coerce"),
            "variable": var,
            "unit": unit,
            "station_id": df[sid].astype(str) if sid else None,
            "station_name": df[sname].astype(str) if sname else None,
            "source": "NWDP",
            "lat": pd.to_numeric(df[lat], errors="coerce") if lat else None,
            "lon": pd.to_numeric(df[lon], errors="coerce") if lon else None,
            "method": "observed",
            "flag": "; ".join(flag) or None,
            "file": file,
        }))
    out = pd.concat(frames, ignore_index=True).dropna(subset=["time"])
    return out[TIDY_COLUMNS], None


def tidy_cwc(df: pd.DataFrame, file: str, name=None):
    """CWC FFS files: wse (m) and discharge (m3/s)."""
    if "time" not in df.columns:
        return None, "no time column"
    t = pd.to_datetime(df["time"], errors="coerce")
    parts = []
    base = {"station_id": df.get("station_code"), "station_name": name, "source": "CWC",
            "lat": df.get("lat"), "lon": df.get("lon"), "file": file}
    if "wse" in df.columns:
        parts.append(pd.DataFrame({**base, "time": t, "value": pd.to_numeric(df["wse"], errors="coerce"),
                                   "variable": "water_level", "unit": "m", "method": "observed", "flag": None}))
    if "discharge" in df.columns:
        src = df.get("discharge_source")
        derived = src.notna() if src is not None else pd.Series(False, index=df.index)
        meth = pd.Series("observed", index=df.index).where(~derived, src.astype(str) if src is not None else "observed")
        parts.append(pd.DataFrame({**base, "time": t, "value": pd.to_numeric(df["discharge"], errors="coerce"),
                                   "variable": "discharge", "unit": "m3/s", "method": meth,
                                   "flag": pd.Series(None, index=df.index).where(~derived, "estimated from stage via rating curve")}))
    if not parts:
        return None, "no water level or discharge columns"
    if "water_depth" in df.columns:  # wse - gauge zero, written when the zero is known
        at_zero = pd.to_numeric(df["water_depth"], errors="coerce").abs() < 1e-6
        for part in parts:
            note = f"{GAUGE_ZERO_FLAG} (stage equals gauge zero: dry gauge or no reading)"
            old = part["flag"] if "flag" in part else pd.Series(None, index=part.index)
            part["flag"] = [(f"{note}; {f}" if isinstance(f, str) else note) if z else f
                            for z, f in zip(at_zero, old)]
    out = pd.concat(parts, ignore_index=True).dropna(subset=["time", "value"])
    return out[TIDY_COLUMNS], None


def tidy_rsms(df: pd.DataFrame, file: str):
    if "storage_bcm" not in df.columns or "entry_date" not in df.columns:
        return None, "RSMS columns not as expected"
    out = pd.DataFrame({
        "time": pd.to_datetime(df["entry_date"], errors="coerce"),
        "value": pd.to_numeric(df["storage_bcm"], errors="coerce"),
        "variable": "reservoir_storage", "unit": "BCM",
        "station_id": df.get("reservoir_unique_id"), "station_name": df.get("reservoir_name"),
        "source": "CWC-RSMS", "lat": pd.to_numeric(df.get("latitude"), errors="coerce"),
        "lon": pd.to_numeric(df.get("longitude"), errors="coerce"),
        "method": "observed", "flag": None, "file": file,
    })
    return out.dropna(subset=["time"])[TIDY_COLUMNS], None


def tidy_wris(df: pd.DataFrame, file: str, title: Optional[str] = None):
    """Map India-WRIS OpenAPI observation records to tidy schema."""
    time_col = None
    for c in ("dataTime", "data_time", "time", "date", "monitoring date"):
        if c in df.columns:
            time_col = c
            break
    if time_col is None:
        return None, "no recognizable time column in WRIS data"

    val_col = None
    for c in ("dataValue", "data_value", "value", "reading"):
        if c in df.columns:
            val_col = c
            break
    if val_col is None:
        return None, "no recognizable dataValue column in WRIS data"

    t = pd.to_datetime(df[time_col], errors="coerce")
    v = pd.to_numeric(df[val_col], errors="coerce")

    # Determine variable
    desc_str = ""
    for col in ("description", "datatypeCode", "stationType"):
        if col in df.columns:
            non_null = df[col].dropna()
            if not non_null.empty:
                desc_str += " " + str(non_null.iloc[0])

    # what was asked for says what the file holds; station names and folders are not evidence
    var = (wris_variable(_wris_file_dataset(file)) or wris_variable(title) or infer_variable(desc_str))
    if var is None:
        return None, "variable of this WRIS file is not known"

    # Unit
    raw_unit = None
    if "unit" in df.columns:
        u_vals = df["unit"].dropna()
        if not u_vals.empty:
            raw_unit = str(u_vals.iloc[0])
    unit, known = normalise_unit(raw_unit)
    flag = []
    if not raw_unit:
        unit = VARIABLES[var][0]
        flag.append("unit not stated by provider; default assumed")
    elif not known:
        flag.append(f"unit '{unit}' not recognised; kept as reported")

    sid = df["stationCode"] if "stationCode" in df.columns else (df["station_code"] if "station_code" in df.columns else None)
    sname = df["stationName"] if "stationName" in df.columns else (df["station_name"] if "station_name" in df.columns else None)
    if sname is None and title:
        sname = pd.Series(title, index=df.index)

    # acquisition mode (manual / telemetry) is still an observation: keep it in flag, not method
    flags = "; ".join(flag) or None
    if "dataAcquisitionMode" in df.columns:
        mode = df["dataAcquisitionMode"].dropna().astype(str).str.lower()
        note = pd.Series("acquisition mode: " + mode, index=mode.index)
        flags = note.str.cat([flags] * len(note), sep="; ") if flags else note
        flags = flags.reindex(df.index)

    # One WRIS station can report several series at the same times. Gauge readings above a
    # local zero (HZS) must not share a variable with sea-level elevations (HHS, HHT).
    variable = pd.Series(var, index=df.index)
    code = df["datatypeCode"].astype(str).str.upper() if "datatypeCode" in df.columns else pd.Series("", index=df.index)
    desc = df["description"].fillna("").astype(str) if "description" in df.columns else pd.Series("", index=df.index)
    if var == "water_level":
        variable[(code == "HZS") | desc.str.rstrip().str.endswith("(0)")] = "gauge_height"
    if desc.str.len().any():
        base = flags if isinstance(flags, pd.Series) else pd.Series(flags, index=df.index)
        flags = pd.Series(["; ".join(x for x in (f"series: {d}" if d else None, b if isinstance(b, str) else None) if x) or None
                           for d, b in zip(desc, base)], index=df.index)

    lat = pd.to_numeric(df["latitude"], errors="coerce") if "latitude" in df.columns else None
    lon = pd.to_numeric(df["longitude"], errors="coerce") if "longitude" in df.columns else None

    out = pd.DataFrame({
        "time": t,
        "value": v,
        "variable": variable,
        "unit": unit,
        "station_id": sid.astype(str) if sid is not None else None,
        "station_name": sname.astype(str) if sname is not None else None,
        "source": "WRIS",
        "lat": lat,
        "lon": lon,
        "method": "observed",
        "flag": flags,
        "file": file,
    })
    return out.dropna(subset=["time", "value"])[TIDY_COLUMNS], None


def _read_with_header(path: Path) -> pd.DataFrame:
    ext = path.suffix.lower()
    if ext == ".csv":
        return pd.read_csv(path, comment="#", low_memory=False)
    if ext == ".xlsx":
        return pd.read_excel(path, sheet_name="timeseries")
    if ext == ".json":
        return pd.read_json(path, orient="records", convert_dates=False)
    raise ValueError(f"{ext} not supported by load(); use csv, xlsx or json")


def load(run) -> pd.DataFrame:
    """Load fetched data as one tidy table.

    *run* is the DataFrame returned by ``fetch`` (uses its ``path``/``source``/
    ``title`` columns), a path to a ``manifest*.json``, or an output directory
    (all items of its newest manifest).
    """
    import json

    if isinstance(run, (str, Path)):
        p = Path(run)
        if p.is_dir():
            ms = sorted(p.glob("manifest*.json"), key=lambda x: x.stat().st_mtime)
            if not ms:
                raise FileNotFoundError(f"No manifest*.json in {p}; nothing to load.")
            p = ms[-1]
        items = pd.DataFrame(json.loads(p.read_text())["items"])
    else:
        items = run
    frames, unmapped = [], []
    for _, it in items.iterrows():
        path = it.get("path")
        if not path or str(it.get("status")) not in ("saved", "skipped") or pd.isna(path):
            continue
        path = Path(path)
        if not path.exists():
            unmapped.append({"file": str(path), "reason": "file missing"})
            continue
        if wrong_groundwater_file(it):
            unmapped.append({"file": str(path), "reason": GROUNDWATER_REFETCH})
            continue
        try:
            raw = _read_with_header(path)
            src = it.get("source")
            if src == "NWDP":
                out, why = tidy_nwdp(raw, str(it.get("title", "")), str(path))
            elif src == "CWC":
                out, why = tidy_cwc(raw, str(path), str(it.get("title")) if it.get("title") else None)
            elif src == "CWC-RSMS":
                out, why = tidy_rsms(raw, str(path))
            elif src == "WRIS":
                out, why = tidy_wris(raw, str(path), str(it.get("title")) if it.get("title") else None)
            else:
                out, why = None, f"unknown source {src!r}"
        except Exception as e:
            out, why = None, str(e)
        if out is None:
            unmapped.append({"file": str(path), "reason": why})
        else:
            frames.append(out)
    res = pd.concat(frames, ignore_index=True) if frames else _empty()
    res.attrs["unmapped"] = unmapped
    res.attrs["swift_type"] = "tidy"
    return res
