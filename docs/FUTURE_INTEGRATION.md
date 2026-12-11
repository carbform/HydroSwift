# Roadmap and Known Limits

What HydroSwift cannot do yet.

## India-WRIS

* Search does not query WRIS: entries reuse the CWC station table, so WRIS-only stations are not listed and a listed station may have no WRIS data.
* Station metadata from WRIS (state and district lists) is not used for discovery.
* WRIS groundwater is listed by district, from India-WRIS's own list of CGWB wells (packaged; `hs.refresh_wris_districts()` updates it). Single wells cannot be picked before download, and a listed district can still have no readings: Ranipet and Chengalpattu have wells listed but returned none in 2024.
* Groundwater signs differ: telemetry readings are usually negative and manual ones positive. Files keep them as reported; choose how to treat them under **Filter data** before reading averages.
* WRIS has no wind speed or pan evaporation dataset. Wind **direction** and **evapotranspiration** are separate variables.
* Water quality files download but are not yet read into Analysis or `hs.load`.
* Sediment and wind direction were checked against live WRIS data. Soil moisture, snowfall and evapotranspiration returned nothing in any place tried, so their labels are unchecked.
* WRIS reservoir records name a reservoir instead of a station, so they are not listed yet. Use NWDP or the CWC reservoir bulletin.
* Level and discharge listed together give the second one an ID like `<station>:River_Water_Discharge`.

* The portal sometimes answers "no data" for dates that have readings. HydroSwift asks again, in halves, but cannot prove a gap is real.
* Long ranges are read in short windows: about a minute for one district-year of groundwater.

## NWDP

* The portal has no date filter, so a short date range still reads the whole resource.
* Results carry no coordinates, so they are not drawn on maps and are left out of GeoPackage output.
* `xlsx` output is not available.

## CWC

* The station list is a packaged table, refreshed with `hs.refresh_cwc_stations()`.
* Discharge is only estimated from stage with rating curves.

Requests and fixes are welcome on [GitHub](https://github.com/carbform/HydroSwift/issues).
