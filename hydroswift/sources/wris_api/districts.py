"""Districts that have CGWB groundwater wells, as India-WRIS names them.

India-WRIS fetches groundwater by state and district name, and its data
service has no list of either. Its map service does: the layer of
groundwater-level stations names each well's agency, state and district,
spelled the way the data service expects (it ignores case). This module
keeps a packaged snapshot of that list, one row per district:

    state, district, wells, lat, lon, basins

``lat``/``lon`` is the mean position of the district's wells (leaving out
wells far from the rest, which are misplaced in the layer) and ``basins``
the CWC basins those wells lie in (";"-separated). ``refresh_cgwb_districts``
rebuilds it from the live layer.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import pandas as pd

LAYER = ("https://arc.indiawris.gov.in/server/rest/services/NWIC/"
         "GroundwaterLevel_Stations/MapServer/0/query")
PACKAGED_CSV = Path(__file__).parent / "cgwb_districts.csv"
CACHE_FILE = Path.home() / ".swift_cache" / "cgwb_districts.csv"
COLUMNS = ["state", "district", "wells", "lat", "lon", "basins"]
# wells placed outside India are typing errors in the layer (e.g. latitude 2.3 for 24.3)
_IN_INDIA = "lat BETWEEN 6 AND 38 AND long BETWEEN 68 AND 98"
MAX_SPREAD = 2.0  # degrees from the district's median well; the largest districts span about 3


def load_cgwb_districts() -> pd.DataFrame:
    """The district list: a refreshed copy if there is one, else the packaged snapshot."""
    for path in (CACHE_FILE, PACKAGED_CSV):
        if path.exists():
            df = pd.read_csv(path, dtype={"basins": str}, keep_default_na=False, na_values={"lat": [""], "lon": [""]})
            return df[COLUMNS]
    return pd.DataFrame(columns=COLUMNS)


def _wells(session, timeout: int) -> pd.DataFrame:
    rows, offset = [], 0
    while True:
        reply = session.get(LAYER, params={
            "where": f"agency_name='CGWB' AND {_IN_INDIA}", "outFields": "state_name,district_name,lat,long",
            "returnGeometry": "false", "orderByFields": "objectid", "resultOffset": offset,
            "resultRecordCount": 1000, "f": "json"}, timeout=timeout, verify=False).json()
        if reply.get("error"):
            raise RuntimeError(f"India-WRIS map service: {reply['error'].get('message', reply['error'])}")
        batch = [f["attributes"] for f in reply.get("features", [])]
        rows += batch
        offset += len(batch)
        if not batch or not reply.get("exceededTransferLimit"):
            return pd.DataFrame(rows)


def _basin_of(points: pd.DataFrame) -> pd.Series:
    """CWC basin of each well, '' outside every basin. Needs shapely."""
    from shapely import STRtree, points as make_points
    from shapely.geometry import shape

    from hydroswift.core.boundaries import canonical_basin, load_basin_geojson

    features = load_basin_geojson("all").get("features", [])
    shapes = [shape(f["geometry"]) for f in features]
    names = [canonical_basin(f["properties"].get("Basin_Name")) or f["properties"].get("Basin_Name")
             for f in features]
    tree = STRtree(shapes)
    found = pd.Series("", index=points.index)
    well_idx, basin_idx = tree.query(make_points(points["long"], points["lat"]), predicate="within")
    found.iloc[well_idx] = [names[i] for i in basin_idx]
    return found


def build_table(wells: pd.DataFrame) -> pd.DataFrame:
    """One row per district from a table of wells (state_name, district_name, lat, long)."""
    wells = wells.dropna(subset=["state_name", "district_name"]).copy()
    wells["state_name"] = wells["state_name"].astype(str).str.strip()
    wells["district_name"] = wells["district_name"].astype(str).str.strip()
    wells = wells[wells["district_name"] != ""]
    try:
        wells["basin"] = _basin_of(wells)
    except ImportError:  # shapely is optional; basin searches then fall back to the CWC table
        wells["basin"] = ""
    wells["key"] = wells["district_name"].str.lower()
    rows = []
    for (state, _), group in wells.groupby(["state_name", "key"], sort=True):
        # the spelling most wells use; India-WRIS matches the name without regard to case
        name = group["district_name"].value_counts().idxmax()
        # Many wells carry a district's name but lie hundreds of km away, sometimes most of them
        # (Anantapur). The district is where its wells are densest: the 1-degree cell holding most.
        cells = list(zip(group["lat"].round(0), group["long"].round(0)))
        lat, lon = max(set(cells), key=cells.count)
        near = group[((group["lat"] - lat).abs() < MAX_SPREAD) & ((group["long"] - lon).abs() < MAX_SPREAD)]
        basins = sorted({b for b in near["basin"] if b})
        rows.append({"state": state, "district": name, "wells": len(group),
                     "lat": round(float(near["lat"].mean()), 4), "lon": round(float(near["long"].mean()), 4),
                     "basins": ";".join(basins)})
    return pd.DataFrame(rows, columns=COLUMNS)


def refresh_cgwb_districts(path: Optional[Path] = None, timeout: int = 120) -> pd.DataFrame:
    """Rebuild the district list from India-WRIS (about 40 requests) and save it."""
    import requests
    import urllib3

    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    with requests.Session() as session:
        table = build_table(_wells(session, timeout))
    if table.empty:
        raise RuntimeError("India-WRIS listed no CGWB wells; the saved district list was kept")
    target = Path(path) if path else CACHE_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(target, index=False)
    return table


if __name__ == "__main__":  # python -m hydroswift.sources.wris_api.districts  -> rebuild the packaged copy
    print(json.dumps({"districts": len(refresh_cgwb_districts(PACKAGED_CSV))}))
