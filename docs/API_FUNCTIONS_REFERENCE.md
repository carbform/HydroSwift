# API Functions Reference

All functions are available from `import hydroswift as hs`.

## Find, review, get

| Function | Purpose |
| :--- | :--- |
| `search(query=None, location=None, sources=None, *, period=None, ids=None, basin=None, state=None, cross_boundary=True)` | Search sources; provenance in `attrs["source_status"]` and `attrs["partial"]`. |
| `estimate(table, *, network=True)` | Add `EstRecords` and `EstNote` (counts from NWDP only). |
| `save_catalog(table, path)` / `load_catalog(path)` | Save or reload a catalog with its provenance. |
| `fetch(table, *, output_dir="output", period=None, start_date=None, end_date=None, format="csv", overwrite=False, rc_discharge=True, resume=True, progress=None, cancel=None, quiet=True, max_records=500000, workers=4)` | Download, write a manifest, return one row per item. |

## Use

| Function | Purpose |
| :--- | :--- |
| `load(run)` | Tidy long table from a fetch result, output folder or manifest. |
| `merge(run, output="output/merged.parquet")` | Write the tidy table as `.parquet`, `.csv`, `.json` or `.gpkg`. |
| `plot(run, output_dir="output/plots", *, kind="timeseries", variable=None, station_id=None, thresholds=True, interactive=False, max_series=60, figsize=None, dpi=150)` | Figures; `kind` is `timeseries`, `hydrograph`, `hyetograph`, `rating_curve`, `compare` or `fdc`. |
| `map(data, output="output/map.html", **options)` | Leaflet map of a catalog or tidy table. `map_data` is the same function. Options include `basemap`, `color_by`, `cluster`, `alert_highlight`, `geojson_layers`. |

## Analysis

| Function | Purpose |
| :--- | :--- |
| `summary(run)` | Per-series statistics, completeness of the record span, longest gap, gauge-zero count. |
| `resample(run, freq="daily")` | `daily`, `monthly` or `annual` values; rainfall, evaporation, evapotranspiration and snowfall summed, others averaged. |

## Reservoirs

| Function | Purpose |
| :--- | :--- |
| `rsms.daily(output_path=None, timeout=15, max_reservoirs=None)` | Latest storage snapshot of the monitored reservoirs. |
| `rsms.bulletins(from_date="", to_date="", cache_file=None)` | List published weekly bulletins. |
| `rsms.backfill(start_date="2025-05-15", end_date=None, output_csv=None, bulletin_dir="output/cwc/bulletins")` | Download and parse past bulletins. |
| `swot_reservoir_merge(reservoir_shp, swot_observations, gauge_source, ...)` | Combine SWOT observations with in-situ reservoir data (experimental). Also `rsms.build_database`. |

## Utilities

| Function | Purpose |
| :--- | :--- |
| `refresh_cwc_stations()` | Re-download the CWC station table (about 2 minutes). |
| `refresh_wris_districts()` | Re-download India-WRIS's list of districts with CGWB groundwater wells (a few seconds). |
| `help()`, `cli_help()`, `cite()`, `coffee()` | Help text, CLI reference, citation. |

See the [Python API Guide](PYTHON_API_GUIDE.md) and [Dashboard Guide](GUI_GUIDE.md).
