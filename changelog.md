# Changelog

## Unreleased

* The package now reports version 1.1.0, matching this changelog (it said 1.0.0). `citation.cff` and `hs.cite()` give the same citation and the current repository address; `cite()` no longer names a journal.
* `hyswift gui` turns off Streamlit's usage statistics as intended (the setting was inside a code comment).
* `hs.fetch` and `hyswift get` refuse a format they cannot write (only `csv`, `json`, `xlsx`) before downloading anything. India-WRIS used to save CSV text under a `.parquet` name. For Parquet or GeoPackage, use `hs.merge` / `hyswift merge` after downloading.
* The dashboard map shows only the results the table's filter leaves (**Filter** words and **Sources shown**).

### Water quality and India-WRIS groundwater

* **Water quality files are read into Analysis and `hs.load`.** Each parameter becomes a variable `wq_<parameter>` (`wq_ph`, `wq_chloride` ...) with the file's unit; suspended sediment uses `sediment`. **Analysis → Water quality** plots one parameter at a time and lists the latest sample of each. CWC conductivity written as mS/cm but sized like µS/cm is flagged, not converted.
* **India-WRIS groundwater lists every district India-WRIS has CGWB wells for**, taken from India-WRIS's own well list, not the CWC station table. Each entry shows the number of wells and sits on the map at their mean position. Old names still find a district (Cuddapah finds Kadapa). `hs.refresh_wris_districts()` updates the packaged list.
* **Fixed: searching by the Pennar or Mahanadi basin used the wrong basin** ("East flowing rivers between Mahanadi and Pennar") for the basin's states and map outline.
* Sediment and wind direction from India-WRIS were checked against live data; wind direction's unit `degree` is now read as `deg`.
* **Save search results to JSON** now downloads `catalog.json` through the browser instead of writing it into the download folder, so a path typed on the page is not used for it.

### India-WRIS downloads were incomplete

* **Fixed: long India-WRIS downloads lost and repeated readings while being marked complete.** The portal's paging repeats and drops rows and sometimes answers "no data" part way. HydroSwift now asks for short date windows and asks again when a window comes back empty.
* India-WRIS files saved by earlier versions are not reused, and **Analysis** warns that they may be incomplete. Download them again.

### Search by kind of data

* **Fixed: a search for water quality (and other variables) returned unrelated datasets.** The NWDP portal matches any single word, so "water quality" listed every title containing "water". HydroSwift now sorts the datasets itself.
* The dashboard's **Variable** list is now **Data**: River data, River: water level, River: discharge, Reservoir data, Groundwater data, Water quality data, Rainfall data, Weather data, or a custom keyword (all words must match). The same names work in `hs.search` and `hyswift search`; `water level` now means river and canal levels only.
* India-WRIS no longer lists reservoir rows: its reservoir records have no station code, so those downloads could not work.
* India-WRIS groundwater works: one entry per district, downloading every CGWB well in it.
* Fixed: river level, discharge and weather files published by a "Ground Water Department" were loaded as groundwater.
* The groundwater chart draws each reported series separately and warns when signs are mixed.
* **Filter data** in Analysis replaces the gauge-zero tick box and spike field, and adds a choice for groundwater signs that applies to every analysis, including Summary, Compare and Monthly.

### India-WRIS variables

* **Fixed: WRIS groundwater downloads fetched river water level.** Files saved that way are no longer loaded or reused. Download them again.
* Fixed: soil moisture, snowfall, evapotranspiration and sediment were labelled `water_level`. They are now separate variables, and an unrecognised WRIS file is reported instead of being called water level.
* A wind speed or evaporation search no longer returns wind direction or evapotranspiration from WRIS. Wind direction has its own variable.
* Fixed: a repeat WRIS download for another variable could reuse the first variable's file. WRIS files from before this change are downloaded again rather than reused.

### Documentation

* The documentation site now includes the **Web Dashboard** guide.
* Command, API and notebook examples are corrected to match the code (`--source`, `--rows 0-5`, output formats, signatures), and known limits are listed under **Roadmap and Limits**.

### Dashboard layout

* The sidebar is gone: search is one row at the top.
* Results table and map sit side by side, with the selection buttons above the table and **Download** directly below it; format is under **Options**.
* Top bar: **Find & download**, **Analysis**, **Reservoirs**, the **Advanced** switch and **Preferences**.
* **Analysis → Load earlier downloads** reads every manifest in a download folder and loads the files you tick.
* **Download** asks where to save with the system folder window. The folder can also be chosen or typed under **Options**.
* **Clear selection** is gone: each new search starts with an empty selection, and **Unselect shown** remains.
* Sources are listed as NWDP, India-WRIS, CWC. **Location** no longer repeats the organisation for NWDP datasets, and the **ID** column is gone from the table.
* **Fixed: NWDP downloads with a date range dropped every reading that had a clock time** (`DD-MM-YYYY HH:MM`) and reported the item as empty. Such downloads must be run again. The same fix stops day and month being swapped when those files are loaded. The To date now includes the whole day.
* NWDP downloads apply the date range to the whole dataset, not to its first 50,000 rows. The limit is now 500,000 rows *kept* per item, and an item that reaches it is marked incomplete.
* The per-source count boxes are gone from the results; a warning still names any source that failed or is partial.
* Maps still show station markers (ungrouped) when the marker-grouping library cannot be downloaded.
* India-WRIS file names now carry the requested dates, so a download of another range no longer overwrites the earlier file.
* **From** and **To** are calendar date pickers, so a search or download can cover part of a year.
* A new search no longer clears the data in Analysis; the next download or load replaces it.

### Analysis, Advanced mode and footer

* **Visualize:** summary and completeness, daily/monthly/annual aggregation, station comparison, monthly pattern, warning and danger exceedance events, FDC from daily means, optional exclusion of gauge-zero readings and spikes, CSV download of tables.
* **API and CLI:** `hs.summary()`, `hs.resample()` and `hyswift stats`.
* **Data flag:** CWC stage equal to the gauge zero is marked `qc:gauge_zero` in `flag` (values unchanged).
* **Advanced mode:** a docked terminal panel with the source log (hidden in normal mode) and a console for `hyswift` commands that update the page. It is not a shell, and is off unless the dashboard listens on localhost.
* **Changed:** `hyswift-gui` now listens on localhost only. Footer is one line; the disclaimer and source links are in About.

### Dashboard usability

* Tick individual stations in **Select Stations** (nothing is pre-selected; the pop-up is gone).
* Each source's status, skipped rows and assumptions are shown after a search.
* Downloads run in the background with progress, **Cancel** and **Retry failed**; **Estimate size** asks sources for record counts.
* Year inputs are validated; the layout stacks on narrow screens.
* Map Layers, Select Stations and Visualize are a view switch that stays put (tabs jumped back to the map on each change).

### Data-correctness fixes

* **WRIS:** only the requested station's rows are saved (previously a whole district's rows could be saved under one station). Request failures are reported as errors, all pages are read, and search entries state that they reuse the CWC station table. Re-download WRIS files made with earlier versions.
* **WRIS tidy data:** `method` is `observed`; the acquisition mode (manual/telemetry) moved to `flag`.
* **WRIS water levels:** gauge readings above a local zero are now the separate variable `gauge_height`; they were mixed with sea-level elevations under `water_level`. The WRIS series name is kept in `flag`. Earlier files held at most the first 1,000 rows of a district reply.
* **Rating curves:** discharge estimated from stage is no longer fitted (dashboard and `plot(kind="rating_curve")`).
* **Dashboard:** Parquet/GeoPackage/JSON now write a combined file (station files stay CSV); CWC warning/danger lines are drawn; plots match variables exactly and keep sources separate.
* **CWC:** `format="json"` now writes a file instead of reporting success without one. `merge()` also writes `.json`.

### Unified engine (breaking)

* **GUI rebuilt as one Find -> Review -> Get -> Use screen** on the shared engine: source-status strip, provenance columns (matched on, coverage, not stated by source), request list, size estimate, progress with Cancel, run results with plot and merge. The Configuration, Results and Unified Search tabs are gone.
**One workflow: Find -> Review -> Get -> Use** (`search` -> `estimate` -> `fetch` -> `load`).
- New engine (`swift_app/engine.py`): fixed catalog schema; NWDP, CWC flood-forecasting and CWC RSMS adapters; per-source status (`attrs['source_status']`, `attrs['partial']`); `Inferred` column; `manifest.json` for every fetch.
- NWDP: search now pages through all results and reports errors/truncation instead of returning "no data"; dates are parsed as DD-MM-YYYY (they were being read month-first); coverage is taken from the resource name; the date range is applied to every download; empty resources are counted, not dropped silently.
- `search(period=, ids=, basin=, state=)`; exact filters alongside the substring `location`.
- `estimate()`, progress callback and cancel event on `fetch()`, resume only when the same ID and requested range are already in a manifest.
- `load()` returns one tidy long table with a fixed variable vocabulary and units; files that do not fit are reported, never guessed. `merge()` (csv/parquet/gpkg) and `plot()` are built on it.
- CWC: rating-curve discharge is on by default and labelled as estimated; data are written under `cwc/<basin>/`.
- New CLI: `hyswift search | get | show | merge | plot | rsms`, guided mode when run without arguments.
- GUI: the CWC expert tab and emoji labels are removed (emoji rendering crashed Qt on some systems); the full GUI redesign follows.

**Removed** (accessing them raises an error that names the replacement): `get_wris_data`, `get_cwc_data`, `wris.*`, `cwc.*`, `nwdp.*`, `wris_stations`, `cwc_stations`, `merge_only`, `plot_only`, `swot_merge`, the flat CLI flags (`-b`, `-q`, `--cwc-basin`, `--merge`, `--plot-only`, ...) and the old interactive wizard. WRIS access had already been merged into NWDP upstream. The CWC station-metadata CSV export, per-basin GeoPackage merging and the WRIS/CWC `swot_merge` GeoPackage were dropped; the reservoir database builder (`swot_reservoir_merge`, `hyswift rsms build`) is kept.

## 1.1.0 — Arctic Amsterdam (RSMS & SWOT Reservoir Harmonization)
- **CWC RSMS Integration**: Added dedicated client (`swift_app.cwc_rsms`) for the Central Water Commission Reservoir Storage Monitoring System (`https://rsms.cwc.gov.in`).
- **AES-128 Cryptographic Engine**: Reverse-engineered dynamic secret-key handshake, AES-128-CBC payload encryption/decryption, and HMAC-SHA256 request signing for authenticated RSMS endpoints.
- **Daily Snapshot Tracker**: Added real-time tracking of 180+ major reservoirs via GeoServer WFS centroids and `api/getReservoir-details` (`hydroswift.rsms.daily` and CLI `--rsms-daily`).
- **Weekly Bulletin Archive & PDF Extractor**: Automated downloading and layout-preserving parsing of official CWC weekly reservoir bulletins (`hydroswift.rsms.bulletins`, `hydroswift.rsms.backfill`, CLI `--rsms-bulletins`, `--rsms-backfill`).
- **Unified SWOT & Gauge Database Pipeline**: Integrated multi-source harmonization linking SWOT KaRIn satellite passes ($\pm 3.5\text{ days}$) to in-situ gauge measurements and reservoir polygon shapefiles (`hydroswift.swot_reservoir_merge`, CLI `--swot-reservoir-merge`).
- **Automatic Data Hygiene Filters**: Integrated automated detection and rectification of transcription outliers (Manikdoh 10× clerical error and Rihand ft $\leftrightarrow$ m shift).
- **Multi-Format Storage**: Automated export to standardized GeoPackage (with spatial `reservoirs` layer and observation tables), SQLite DB with index optimizations, and compressed Parquet.

## 1.0.0 — Arctic Amsterdam
- Implement Background Logging with `hydroswift.log`
- Introduce `--quiet` mode for clean script/terminal integration
- `--coffee` mode now runs in background with quiet mode enabled
- Build exponential backoff logic for CWC API requests

## 0.4.1 — Delta Delhi - Hotfix/CLI updates
- Full CWC Output Standardization (matching WRIS API schema)
- Added dedicated `--list` argument for indexing available WRIS basins and finding CWC stations
- Removed deprecated `--stations` and `--geopackage` flags to declutter workflow
- Migrated GeoPackage building logic directly into `--merge` for WRIS and CWC
- Basin name input via `-b` can now accept corresponding index numbers
- Added non-blocking animated `--coffee` flag
- Fixed missing variables and import dependencies

## 0.4.0 — Delta Delhi
- Basin auto-discovery
- Parallel station downloads
- Resume interrupted downloads
- GeoPackage export
- CLI improvements

## 0.3.0 — Cryo Copenhagen
- WRIS API reverse engineering
- Initial API download implementation