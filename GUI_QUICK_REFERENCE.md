# HydroSwift Dashboard - Quick Reference Card

## 🚀 Quick Launch

### Terminal
```bash
# Recommended command:
hyswift gui

# Or direct entry point:
hyswift-gui
```
Launches automatically in your browser at `http://localhost:8501`.

---

## 🧭 Navigation

| Control | Purpose |
| :--- | :--- |
| **Find & download** | Search row, station table and map on one screen. |
| **Analysis** | Analyses of downloaded data, including earlier downloads loaded from their folder. |
| **Reservoirs** | CWC RSMS storage bulletin and map. |
| **Advanced** | Terminal panel at the bottom: `hyswift` console (localhost only) and source log. |
| **Preferences** | Dark mode, help, about and disclaimer. |

## 🗺️ Workflow

1. Choose place, **Data** (River, Reservoir, Groundwater, Water quality, Rainfall, Weather or Custom) and From/To dates, then **Search**.
2. Tick stations in the table.
3. **Download (n)** and pick the folder; use **Options** for the format.
4. **Open in Analysis →**.

---

## 📊 Analyses (Analysis view)

Time series · Summary & data quality · Compare stations · Monthly pattern · Warning & danger exceedance · Flow duration curve · Rating curve · Rainfall · Groundwater.

**Filter data** applies to all of them: gauge-zero readings, spikes, and groundwater signs (as reported, all as depth, positive only, negative only). Downloaded files are not changed.

---

## 🌊 Reservoir Status Module (CWC RSMS)

* **Fetch Live Status**: Retrieves live levels, FRL, DSL, and storage from CWC RSMS portal and GeoServer WFS.
* **KPI Metrics**: Monitored Reservoirs, Total Live Capacity (BCM), Current Storage Monitored (BCM and %), and Critical Reservoirs (<40%).
* **National Reservoir Map**: Interactive pins with storage percentage, capacity, and current water levels.
* **Export CSV**: Download complete national reservoir table with one click.
