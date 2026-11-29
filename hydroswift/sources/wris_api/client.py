"""Client for the official India-WRIS OpenAPI 3.0 REST API catalog."""

from __future__ import annotations

import time
from datetime import timedelta
from typing import Any, Dict, List, Optional
import urllib3
import pandas as pd
import requests

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


VARIABLE_ENDPOINTS: Dict[str, str] = {
    "rainfall": "RainFall",
    "water_level": "River Water Level",
    "river_water_level": "River Water Level",
    "discharge": "River Water Discharge",
    "river_discharge": "River Water Discharge",
    "groundwater_level": "Ground Water Level",
    "groundwater": "Ground Water Level",
    "ground_water": "Ground Water Level",
    "ground_water_level": "Ground Water Level",
    "reservoir": "Reservoir",
    "reservoir_level": "Reservoir",
    "reservoir_storage": "Reservoir",
    "temperature": "Temperature",
    "humidity": "Relative Humidity",
    "relative_humidity": "Relative Humidity",
    "wind_direction": "Wind Direction",
    "solar_radiation": "Solar Radiation",
    "solar": "Solar Radiation",
    "atm_pressure": "Atmospheric Pressure",
    "soil_moisture": "Soil Moisture",
    "evapotranspiration": "Evapo Transpiration",
    "sediment": "Suspended Sediment ",
    "snowfall": "SnowFall",
}


def normalize_wris_variable(var_name: Optional[str]) -> Optional[str]:
    """Resolve user query string to official WRIS API endpoint dataset name.

    WRIS has no wind speed or pan evaporation dataset, so those resolve to None
    rather than to wind direction or evapotranspiration.
    """
    if not var_name:
        return None
    cleaned = str(var_name).strip().lower().replace("-", "_").replace(" ", "_")
    # a dataset's own name comes first: "Ground Water Level" also contains "water_level"
    letters = "".join(c for c in cleaned if c.isalpha())
    for endpoint in VARIABLE_ENDPOINTS.values():
        if letters == "".join(c for c in endpoint.lower() if c.isalpha()):
            return endpoint
    if cleaned in VARIABLE_ENDPOINTS:
        return VARIABLE_ENDPOINTS[cleaned]
    for key in sorted(VARIABLE_ENDPOINTS, key=len, reverse=True):
        if key in cleaned:
            return VARIABLE_ENDPOINTS[key]
    return None


class WrisError(RuntimeError):
    """The India-WRIS API could not be queried (distinct from "no data")."""


class WrisClient:
    """REST client for India-WRIS API catalog."""

    BASE_URL = "https://indiawris.gov.in"
    PAGE_SIZE = 1000   # server maximum
    FIRST_WINDOW = 7   # days asked for at first; then widened or narrowed to fit the replies
    WIDEST_WINDOW = 366
    MAX_REQUESTS = 3000  # safety stop; reported as incomplete, never silent
    MAX_DAY_PAGES = 100
    ATTEMPTS = 3       # per request

    def __init__(self, base_url: str = BASE_URL, verify: bool = False, timeout: int = 25):
        self.base_url = base_url.rstrip("/")
        self.verify = verify
        self.timeout = timeout
        self.last_fetch: Dict[str, Any] = {"complete": True, "error": None}
        self.session = requests.Session()
        self.session.verify = verify
        self.session.headers.update({
            "User-Agent": "HydroSwift/1.0",
            "Accept": "application/json",
        })

    def fetch_admin(
        self,
        variable: str,
        state_name: str,
        district_name: str,
        start_date: str,
        end_date: str,
        agency_name: str = "CWC",
        page: int = 0,
        size: int = 1000,
        cancel: Any = None,
        progress: Any = None,
    ) -> List[Dict[str, Any]]:
        """Fetch all observations via Administrative hierarchy (State / District).

        Follows every page. Returns [] when the server reports no data and
        raises :class:`WrisError` when the request fails.
        """
        ep = normalize_wris_variable(variable) or variable
        params = {
            "stateName": state_name,
            "districtName": district_name,
            "agencyName": agency_name,
            "startdate": start_date,
            "enddate": end_date,
            "download": "false",
        }
        return self._post_all(f"{self.base_url}/Dataset/{ep}", params, page, size, cancel, progress)

    def fetch_basin(
        self,
        variable: str,
        basin_name: str,
        tributary_name: str,
        start_date: str,
        end_date: str,
        agency_name: str = "CWC",
        page: int = 0,
        size: int = 1000,
        cancel: Any = None,
        progress: Any = None,
    ) -> List[Dict[str, Any]]:
        """Fetch all observations via Basin hierarchy (Major Basin / Tributary).

        Same paging and error behaviour as :meth:`fetch_admin`.
        """
        ep = normalize_wris_variable(variable) or variable
        params = {
            "basinName": basin_name,
            "tributaryName": tributary_name,
            "agencyName": agency_name,
            "startdate": start_date,
            "enddate": end_date,
            "download": "false",
        }
        return self._post_all(f"{self.base_url}/Dataset/Basin/{ep}", params, page, size, cancel, progress)

    def _post_page(self, url: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        try:
            r = self.session.post(url, params=params, timeout=self.timeout)
            if r.status_code != 200:
                raise WrisError(f"WRIS returned HTTP {r.status_code}: {r.text[:200]}")
            body = r.json()
        except WrisError:
            raise
        except Exception as e:
            raise WrisError(f"WRIS request failed: {e}") from e
        data = body.get("data") or []
        code = body.get("statusCode", 200)
        message = str(body.get("message") or "")
        # the server answers an empty result with statusCode 500 "No data found ..."
        if not data and code != 200 and "no data" not in message.lower():
            raise WrisError(f"WRIS error {code}: {message}")
        return data

    def _retry_page(self, url, params):
        for attempt in range(1, self.ATTEMPTS + 1):
            try:
                return self._post_page(url, params)
            except WrisError:
                if attempt == self.ATTEMPTS:
                    raise
                time.sleep(attempt)

    def _post_all(self, url, params, page, size, cancel, progress=None) -> List[Dict[str, Any]]:
        """Every row between ``startdate`` and ``enddate``, asked for in date windows.

        India-WRIS paging cannot be trusted: between pages it repeats and drops rows, and
        it sometimes answers "no data" for a page that has some. So each request covers
        few enough days to fit in one reply, and an empty reply is asked again.
        """
        size = min(size, self.PAGE_SIZE)
        self.last_fetch = {"complete": True, "error": None, "requests": 0}
        day = pd.Timestamp(params["startdate"]).date()
        last = pd.Timestamp(params["enddate"]).date()
        records: List[Dict[str, Any]] = []
        width = self.FIRST_WINDOW
        doubted = None  # last day of a window that came back empty and is being asked again in halves

        def stop(reason, **extra):
            self.last_fetch.update(complete=False, error=reason, **extra)
            return records

        while day <= last:
            if cancel is not None and cancel.is_set():
                return stop("cancelled", cancelled=True)
            if self.last_fetch["requests"] >= self.MAX_REQUESTS:
                return stop(f"stopped after {self.MAX_REQUESTS} requests; incomplete from {day}")
            end = min(day + timedelta(days=width - 1), last)
            window = {**params, "startdate": day.isoformat(), "enddate": end.isoformat()}
            days = (end - day).days + 1
            try:
                batch = self._window_page(url, window, page, size)
                if len(batch) >= size:  # more than one reply holds
                    if days > 1:
                        width = max(1, days // 4)
                        continue
                    batch, whole = self._one_day(url, window, page, size, batch)
                    if not whole:
                        records.extend(batch)
                        self.last_fetch.update(complete=False, error=(
                            f"{day} has more rows than one reply holds and India-WRIS paging "
                            "is unreliable, so that day may be incomplete"))
                        day = end + timedelta(days=1)
                        continue
            except WrisError as e:
                if not records:
                    raise
                return stop(f"truncated: incomplete from {day}: {e}")
            if not batch and days > 1 and (doubted is None or day > doubted):
                # wrong "no data" replies can repeat for one request, so ask differently too
                doubted, width = end, (days + 1) // 2
                continue
            records.extend(batch)
            if progress is not None and batch:
                progress(len(records), None)
            day = end + timedelta(days=1)
            # aim at replies about two thirds full
            width = min(self.WIDEST_WINDOW, max(1, min(width * 4, int(days * size * 0.65 / len(batch))))
                        if batch else days * 2)
        return records

    def _window_page(self, url, params, page, size):
        """One reply; an empty one is only believed after being given several times."""
        for attempt in range(self.ATTEMPTS):
            if attempt:
                time.sleep(attempt)
            self.last_fetch["requests"] += 1
            batch = self._retry_page(url, {**params, "page": page, "size": size})
            if batch:
                return batch
        return []

    def _one_day(self, url, params, page, size, first):
        """Pages within a single day, which cannot be split further; repeats are removed."""
        found = {}
        batch, number = first, page
        for number in range(page + 1, page + self.MAX_DAY_PAGES):
            found.update({repr(sorted(row.items())): row for row in batch})
            batch = self._window_page(url, params, number, size)
            if len(batch) < size:
                break
        found.update({repr(sorted(row.items())): row for row in batch})
        return list(found.values()), False
