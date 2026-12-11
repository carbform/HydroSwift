# Python API Guide

One workflow: **Find → Review → Get → Use**.

```python
import hydroswift as hs
```

---

## 1. Find: `hs.search`

```python
cat = hs.search(query=None, location=None, sources=None, *, period=None,
                ids=None, basin=None, state=None, cross_boundary=True)
```

| Parameter | Description |
| :--- | :--- |
| `query` | A kind of data (below) or a keyword whose words must all appear, e.g. `"sediment"`. |
| `location` | Case-insensitive substring of what each source has (NWDP: organization; CWC and WRIS: basin, state, district, river). |
| `sources` | Subset of `["NWDP", "CWC", "CWC-RSMS", "WRIS"]`. Default: all. |
| `period` | `("2020", "2024")`, `("2021-01-01", "2023-12-31")` or `"2020:2024"`. Drops rows whose *known* coverage does not overlap. |
| `basin`, `state` | Exact name. A basin also finds NWDP datasets of its states (`cross_boundary=True`). |
| `ids` | List of exact catalog IDs. |

```python
cat = hs.search("rainfall", location="Karnataka", period=("2020", "2022"))
cwc = hs.search("discharge", basin="Krishna", sources=["CWC"])
```

| `query` | NWDP datasets | India-WRIS | CWC FFS |
| :--- | :--- | :--- | :--- |
| `"river data"` | river and canal level, discharge | level, discharge | yes |
| `"water level"` | river and canal level | level | yes |
| `"discharge"` | river and canal discharge | discharge | yes |
| `"reservoir"` | reservoir level, storage, releases; tanks | no | no |
| `"groundwater"` | groundwater and well levels | CGWB wells, by district | no |
| `"water quality"` | surface and ground water quality, suspended sediment | no | no |
| `"rainfall"` | rainfall | rainfall | no |
| `"weather"` | temperature, humidity, wind and other weather | no (search one, e.g. `"temperature"`) | no |

The result is a DataFrame, one row per dataset or station:
`Source, Title, Location, Variable, Resolution, ID, lat, lon, Unit, CoverageStart, CoverageEnd, CoverageKnown, Provider, Endpoint, MatchedOn, Inferred`.

`Inferred` names the fields the source did not state.

!!! note "What a WRIS row means"
    WRIS search entries reuse the CWC station table; WRIS is not queried during search, so a station may turn out to have no WRIS data for the variable. Groundwater is different: one row per district that India-WRIS lists CGWB wells for (with the well count and their mean position), which downloads every well in it. WRIS is read in short date windows because its paging loses rows, so long ranges take a while.

---

## 2. Review: status and size

```python
cat.attrs["source_status"]   # per source: ok, complete, rows, error, note, dropped
cat.attrs["partial"]         # True if a source failed or returned a truncated list

estimated = hs.estimate(cat.head(10))   # EstRecords / EstNote; NWDP only

hs.save_catalog(cat, "output/catalog.json")
cat = hs.load_catalog("output/catalog.json")
```

An NWDP estimate counts the whole resource, because dates are applied after download.

---

## 3. Get: `hs.fetch`

```python
run = hs.fetch(
    cat.head(2),
    output_dir="output",
    period=("2020", "2022"),   # or start_date=..., end_date=...
    format="csv",              # "csv", "json" or "xlsx" (xlsx: CWC and WRIS only); others are refused, use merge() for parquet/gpkg
    overwrite=False,
    resume=True,               # reuse files an earlier manifest recorded for the same request
    rc_discharge=True,         # CWC rating-curve discharge estimate
    max_records=500_000,       # NWDP: most rows kept per item; None = no limit
    workers=4,
    progress=None,             # callable(event dict): item_start, page, item_done
    cancel=None,               # threading.Event
)
```

`run` has one row per item. `status` is `saved`, `skipped`, `empty`, `error` or `cancelled`; also check `complete` and `error`, since a `saved` item can be incomplete. `path`, `records`, `start` and `end` describe the file.

* NWDP has no server-side date filter. `max_records` counts rows kept after the date range is applied.
* WRIS needs dates; without a period it fetches the last 30 days.
* CWC-RSMS returns the latest day only.

---

## 4. Use: load, merge, plot, map

```python
tidy = hs.load(run)          # or hs.load("output") / hs.load("output/manifest.json")
print(tidy[["time", "station_name", "variable", "value", "unit"]].head())
print(tidy.attrs["unmapped"])   # files that did not fit the schema, with the reason

hs.merge(run, "output/observations.parquet")   # .parquet, .csv, .json, .gpkg
hs.plot(run, output_dir="output/plots", kind="timeseries")
hs.map(cat, output="output/stations.html")
```

**Tidy columns:** `time, value, variable, unit, station_id, station_name, source, lat, lon, method, flag, file`.

* `variable`: `rainfall`, `water_level`, `gauge_height`, `discharge`, `groundwater_level`, `reservoir_level`, `reservoir_storage`, `temperature`, `humidity`, `wind_speed`, `solar_radiation`, `atm_pressure`, `evaporation`, and from WRIS also `evapotranspiration`, `soil_moisture`, `snowfall`, `sediment`, `wind_direction`.
* Water quality files (NWDP) give one variable per parameter, named `wq_<parameter>`: `wq_ph`, `wq_chloride`, `wq_dissolved_oxygen`, `wq_nitrate_n` ... with the unit the file states (`mg/L`, `uS/cm`, `NTU`). `flag` says whether the sample is surface water or groundwater. Suspended sediment uses `sediment`. `hs.core.tidy.variable_label("wq_ph")` gives a readable name.
* Units are kept as the provider writes them. CWC writes conductivity as `mS/cm` although its values are µS/cm; those readings are flagged, not converted.
* `method`: `observed`, or `rc_guardian_2024` for discharge estimated from stage.
* `flag`: caveats, e.g. `qc:gauge_zero` or the provider's series name.
* `gauge_height` is a staff reading above a local zero, not an elevation above sea level.

---

## 5. Station statistics

```python
stats = hs.summary(tidy)              # completeness, longest gap, min/median/mean/max
monthly = hs.resample(tidy, "monthly")   # "daily", "monthly", "annual"
```

Rainfall, evaporation, evapotranspiration and snowfall are summed; other variables are averaged (wind direction around the circle).

---

## 6. CWC RSMS reservoirs

```python
res = hs.rsms.daily(output_path="output/cwc_rsms/daily_snapshot.csv")
print(res[["reservoir_name", "storage_bcm", "live_cap_bcm", "entry_date"]].head())

reports = hs.rsms.bulletins(from_date="2025-01-01", to_date="2025-06-01")
hs.rsms.backfill(start_date="2025-05-15", end_date="2025-06-01",
                 output_csv="output/cwc_rsms/bulletins.csv")
```

### SWOT and gauge database (experimental)

```python
hs.swot_reservoir_merge(
    reservoir_shp="reservoirs.shp",
    swot_observations="swot_obs.sqlite",
    gauge_source="gauge_cache/",
    output_gpkg="output/reservoir_swot_gauge.gpkg",
)
```
