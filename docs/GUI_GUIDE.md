# HydroSwift Web Dashboard Guide

The HydroSwift Dashboard is a modern, publication-grade hydrological analysis studio built on Streamlit with a clean, high-contrast subtle neobrutal aesthetic (IBM Plex Mono typography, tactile controls, and hairline borders).

Install the dashboard extra once, then start it from the command line:
```bash
pip install -e ".[gui]"
hyswift gui
# or directly:
hyswift-gui
```
It opens in your browser, usually at `http://localhost:8501`, and listens on this computer only.

---

## Layout

A single top bar holds the three views (**Find & download**, **Analysis**, **Reservoirs**), the **Advanced** switch and **Preferences** (dark mode, help, about). There is no sidebar.

## Find & download

1. **Search row**: *Search by* river basin, state or keyword; the place; **Data** (river, reservoir, groundwater, water quality, rainfall, weather, or a custom keyword); **From** and **To** dates (calendar pickers, or type `YYYY-MM-DD`); **Sources**; **Search**.
2. **Results table** (left; NWDP, then India-WRIS, then CWC): for NWDP datasets, **Location** is the state or basin named in the title and the organisation is under **Provider**. Tick stations; **Select all shown** and **Unselect shown** above it, with filters by words or source. Nothing is selected automatically, and each **Search** starts with an empty selection.
3. **Download (n)** (below the table): runs in the background with progress, **Cancel download**, and **Retry** for failed or incomplete items. It opens your system's folder window; cancelling it downloads nothing. When the dashboard is reached from another computer, or no window can be shown, files go to the folder set under **Options**. **Options** holds the download folder (type it or press **Browse…**; the folder window from **Download** starts there), the format (`csv`, `parquet`, `gpkg`, `json`; station files stay CSV), **Estimate size** and **Save search results to JSON** (your browser downloads `catalog.json`).
4. **Map** (right): stations by source; **Layers** toggles the India boundary, CWC basins and major aquifers. In narrow windows the map moves below the table.
   * **India National Boundary**: official survey boundary (clicks disabled so markers are never shadowed).
   * **CWC River Basins**: Central Water Commission major basin polygons; the map zooms to the chosen basin.
   * **Major Aquifers**: CGWB / India-WRIS hydrogeological aquifer systems.
   * Markers are coloured by source and sit in their own pane (`stationPane`), so popups stay clickable.

Water quality comes from NWDP only; **Analysis → Water quality** shows it one parameter at a time. India-WRIS lists groundwater by district, with the number of CGWB wells India-WRIS has for it: ticking one downloads every well in it, which takes about a minute per year of data.

The number of results is shown above the table; a source that failed or returned only part of its results raises a warning naming it. Details are in the **Source log** of Advanced mode.

## Analysis

### Load earlier downloads
Open **Load earlier downloads**, choose the folder you downloaded into (the one holding `manifest.json`), tick files and press **Load**. All manifests in the folder are read. Where two files cover the same station and time, the newer file's reading is used. Some India-WRIS files saved by older versions are left out (wrong station or river readings saved as groundwater). Others are listed with a warning that they may be missing or repeating readings. Download both kinds again. Available only when the dashboard runs on your own computer (localhost).

Data in Analysis stays when you run a new search; the next download or load replaces it.
Pick a station and an analysis:
* **Time series**: stage and discharge with CWC warning/danger lines; as reported, daily, monthly or annual; range slider.
* **Summary & data quality**: statistics, completeness, longest gap, gauge-zero count.
* **Compare stations**: one variable across stations.
* **Monthly pattern**: spread by month (totals for rainfall) and departure from that month's average.
* **Warning & danger exceedance**: events with start, end, hours and peak, timed from reading timestamps.
* **Flow duration curve**: from daily mean discharge.
* **Rating curve**: observed discharge only; estimated discharge is never fitted.
* **Rainfall** and **Groundwater**.
* **Water quality**: one parameter at a time (pH, chloride, dissolved oxygen ...) for a sampling site, and a table of the latest sample of each parameter.

**Filter data** corrects what every analysis uses, and the page says how many readings it changed or excluded:

* leave out readings equal to the station's gauge zero;
* leave out spikes above a limit you set;
* for groundwater, choose how to treat signs: as reported, all as depth (drops the minus sign, so a level above ground would be misread), positive readings only, or negative readings only.

Downloaded files are never changed.

---

## Advanced Mode

Turn on **Advanced** (top right) for a terminal panel docked at the bottom of the window. **Source log** shows what each source returned, skipped or assumed; **Console** takes commands that update the page above:

```text
search --basin Cauvery --source CWC --period 2024:2024
select 0,1
get
plot muthankera --kind exceedance
stats --freq monthly --out monthly.csv
```

Type `help` for the full list. Searches and downloads made with the mouse are logged as commands. It is not a system shell. It runs only when the dashboard listens on localhost (the default for `hyswift-gui`).

---

## Module 2: Reservoir Status (CWC RSMS)

Dedicated national reservoir storage monitoring module:
* **Fetch Live Status**: Retrieves real-time storage bulletins for ~180 major Indian reservoirs from the CWC RSMS portal and GeoServer WFS layer.
* **National Storage KPIs**:
  * Total Monitored Reservoirs
  * Total Live Storage Capacity (BCM)
  * Current Live Storage Monitored (BCM and % of capacity)
  * Critical Reservoirs (<40% live capacity)
* **Interactive National Reservoir Map**: Pins reservoirs across India with popup details including Full Reservoir Level (FRL), Dead Storage Level (DSL), Current Storage, and live capacity percentage.
* **Data Table & CSV Export**: Searchable table of all monitored reservoirs with one-click `Export CSV` download.

---

## Preferences, Help & About

**Preferences** (top right) holds:

* **Dark mode**.
* **Help**: a short workflow guide.
* **About and disclaimer**: project overview, authors ([carbform](https://github.com/carbform), [Bharath Reddy](https://github.com/bharathk113)), official data sources and the statutory disclaimer.

A one-line footer notes that HydroSwift is not an official CWC product.
