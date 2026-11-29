"""Kinds of data a search can ask for, and which datasets belong to each.

Sources name their datasets differently and the NWDP text search matches any single
word ("Water quality" finds every title with "water" in it). So a search asks for a
*category*, and datasets are sorted into categories here, from their titles.
"""

from __future__ import annotations

import re
from typing import List, Optional

CATEGORY_LABELS = {
    "river": "River data",
    "water_level": "River: water level",
    "discharge": "River: discharge",
    "reservoir": "Reservoir data",
    "groundwater": "Groundwater data",
    "water_quality": "Water quality data",
    "rainfall": "Rainfall data",
    "weather": "Weather data",
}

ALL_DATA = "All data"
CUSTOM = "Custom..."
STANDARD_VARIABLES: List[str] = [ALL_DATA, *CATEGORY_LABELS.values(), CUSTOM]

# India-WRIS datasets asked for by each category. Groundwater is listed by district.
WRIS_CATEGORY_DATASETS = {
    "river": ["River Water Level", "River Water Discharge"],
    "water_level": ["River Water Level"],
    "discharge": ["River Water Discharge"],
    "groundwater": ["Ground Water Level"],
    "rainfall": ["RainFall"],
}

# search words that mean a whole category (compared on letters only)
_ALIASES = {
    "river": ("river", "river data"),
    "water_level": ("water level", "water_level", "river water level", "surface water level",
                    "river: water level"),
    "discharge": ("discharge", "river discharge", "river water discharge", "river: discharge"),
    "reservoir": ("reservoir", "reservoir data", "reservoir level", "reservoir storage", "reservoirs"),
    "groundwater": ("groundwater", "ground water", "groundwater level", "ground water level",
                    "groundwater data", "gw"),
    "water_quality": ("water quality", "water_quality", "water quality data", "quality"),
    "rainfall": ("rainfall", "rain", "rainfall data"),
    "weather": ("weather", "weather data", "climate", "climate data"),
}


def _letters(text) -> str:
    return "".join(c for c in str(text or "").lower() if c.isalpha())


_BY_ALIAS = {_letters(word): key for key, words in _ALIASES.items() for word in words}


def parse_category(query) -> Optional[str]:
    """The category a search term names, or None for a free keyword."""
    return _BY_ALIAS.get(_letters(query))


def data_category(title) -> str:
    """Category of one dataset title; "other" for map layers and anything unrecognised.

    Order matters: "Ground Water Quality" is water quality, "Reservoir Discharge" is
    reservoir data, and "Ground Water Level" is not a river level.
    """
    text = " ".join(re.sub(r"[^a-z]+", " ", str(title or "").lower()).split())
    if text in ("dam", "reservoir"):  # NWDP map layers, not readings
        return "other"
    # SWQ and GWQ are how some resource and file names abbreviate surface/ground water quality
    if "quality" in text or "sediment" in text or re.search(r"\b[sg]wq\b", text):
        return "water_quality"
    # "level" is required: departments are called "Ground Water Department"
    if re.search(r"^ground ?water\b|ground ?water level|well water level", text):
        return "groundwater"
    if re.search(r"\breservoir|\btank\b", text):
        return "reservoir"
    if "rainfall" in text:
        return "rainfall"
    if "discharge" in text:
        return "discharge"
    if "water level" in text:
        return "water_level"
    if re.search(r"temperature|humidity|\bwind\b|solar|pressure|evapo|soil moisture|snow|sunshine|meteorolog", text):
        return "weather"
    return "other"


def in_category(title, category: str) -> bool:
    found = data_category(title)
    if category == "river":
        return found in ("water_level", "discharge")
    if category == "water_level" and found == "discharge":  # "Water Level and Discharge"
        return "water level" in " ".join(str(title).lower().split())
    return found == category


def matches_keyword(keyword, *texts) -> bool:
    """True when every word of *keyword* appears in the texts."""
    blob = " ".join(str(t or "") for t in texts).lower()
    words = str(keyword).lower().split()
    return all(word in blob for word in words)
