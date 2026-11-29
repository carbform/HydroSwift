# HydroSwift CLI Usage Guide

The `hyswift` command follows the same **Find → Review → Get → Use** workflow as the Python API and the dashboard. `python -m hydroswift` works the same way.

---

## Command overview

```bash
# Guided interactive prompts
hyswift

# Search and save a catalog
hyswift search rainfall --where Karnataka --period 2020:2024 --save cat.json
hyswift search discharge --basin Cauvery --source CWC --save cauvery.json

# Download rows of a saved catalog
hyswift get --from cat.json --rows 0-5 --period 2020:2024 --out output

# Use what was downloaded
hyswift show output
hyswift stats output
hyswift merge output output/merged.parquet
hyswift plot output output/plots
hyswift map output --out output/map.html

# Reservoirs and dashboard
hyswift rsms daily
hyswift gui
```

`hyswift <command> --help` lists every option.

---

## 1. `search`

The query is a kind of data (`"river data"`, `"water level"`, `discharge`, `reservoir`, `groundwater`, `"water quality"`, `rainfall`, `weather`) or a keyword whose words must all appear.

```bash
hyswift search [query] [--where TEXT] [--basin NAME] [--state NAME] [--ids ID1,ID2]
               [--source NAME] [--period P] [--estimate] [--save FILE] [--limit N]
```

| Option | Meaning |
| :--- | :--- |
| `query` | Variable or keyword, e.g. `rainfall`, `discharge`, `"water level"`. |
| `--where TEXT` | Substring of organization, basin, state, district or river. |
| `--basin NAME` | Exact CWC basin name. NWDP datasets of the basin's states are included. |
| `--state NAME` | Exact state name. |
| `--ids` | Comma-separated catalog IDs (exact). |
| `--source` | `NWDP`, `CWC`, `CWC-RSMS` or `WRIS`. Repeat for several; default is all. |
| `--period` | `YYYY:YYYY` or `YYYY-MM-DD:YYYY-MM-DD`. |
| `--estimate` | Add record counts (NWDP only; one request per row). |
| `--save FILE` | Write the catalog and its provenance to JSON. |
| `--limit N` | Rows to print (default 40). The saved catalog keeps all rows. |

```bash
hyswift search "water level" --state Odisha --source CWC --source WRIS --save wl.json
```

Check the per-source status printed above the table: a source that failed or returned only part of its list is marked.

---

## 2. `get`

```bash
hyswift get --from FILE [--rows SPEC] [--period P] [--out DIR] [--format csv|json|xlsx]
            [--overwrite] [--no-rc-discharge]
```

| Option | Meaning |
| :--- | :--- |
| `--from FILE` | Catalog saved by `search --save`. |
| `--rows SPEC` | Row numbers and ranges from 0, e.g. `0,2,5` or `0-9`. Default: all. |
| `--period` | Dates to download. |
| `--out DIR` | Output folder (default `output`). |
| `--format` | `csv` (default), `json` or `xlsx`. NWDP items cannot be saved as `xlsx`. |
| `--overwrite` | Download again even if an earlier manifest has the same request. |
| `--no-rc-discharge` | CWC: stage only, no rating-curve discharge estimate. |

For Parquet or GeoPackage, download first and then use `merge`.

Every run writes `manifest.json` (or a time-stamped `manifest_*.json` if one exists) with the query, per-item status, record counts and dates.

**Date ranges**

* **NWDP** cannot filter by date on the server. HydroSwift reads the resource and keeps the rows in your range, up to 500,000 kept rows per item. An item that reaches the limit is marked incomplete.
* **WRIS** needs dates. Without `--period` it fetches the last 30 days. The dates are part of the file name.
* **CWC-RSMS** is a latest-day snapshot; the period is not applied.

---

## 3. `show` and `stats`

`PATH` is an output folder (its newest manifest is read) or a specific `manifest*.json`.

```bash
hyswift show output
hyswift stats output/manifest.json                      # coverage, gaps, min/mean/max
hyswift stats output --freq monthly --out monthly.csv   # aggregated values
```

`stats` reports completeness of each series between its first and last reading, not of the period you asked for.

---

## 4. `merge`

```bash
hyswift merge output output/merged.parquet
```

Writes one tidy table. The extension picks the format: `.parquet`, `.csv`, `.json` or `.gpkg` (rows with coordinates only; needs `geopandas`).

---

## 5. `plot`

```bash
hyswift plot PATH [DIR] [--kind KIND] [--variable V] [--interactive] [--no-thresholds]
```

* `--kind`: `timeseries` (default), `hydrograph`, `hyetograph`, `rating_curve`, `compare`, `fdc`.
* `--variable`: one variable, e.g. `water_level`.
* `--interactive`: Plotly HTML instead of PNG.
* `--no-thresholds`: no CWC warning and danger lines.

```bash
hyswift plot output output/plots --kind fdc --variable discharge
```

---

## 6. `map`

```bash
hyswift map PATH [--out FILE] [--basemap NAME] [--color-by source|status]
            [--no-cluster] [--no-alerts] [--layer FILE]
```

`PATH` is a catalog JSON, tidy data or an output folder. Results without coordinates (NWDP) are not drawn.

```bash
hyswift map cauvery.json --out output/cauvery.html --basemap satellite
```

---

## 7. `rsms`

CWC Reservoir Storage Monitoring System.

```bash
hyswift rsms daily [--out CSV]
hyswift rsms backfill [--start YYYY-MM-DD] [--end YYYY-MM-DD] [--out CSV] [--bulletin-dir DIR]
hyswift rsms build --reservoir-shp PATH --swot-db PATH --gauge-cache PATH [--out-dir DIR]
```

`backfill` reads PDF bulletins and needs `pdftotext` installed.

---

## 8. `gui`, `cite`

```bash
hyswift gui    # dashboard in your browser, usually http://localhost:8501
hyswift cite   # citation text
```

See the [Dashboard Guide](GUI_GUIDE.md).
