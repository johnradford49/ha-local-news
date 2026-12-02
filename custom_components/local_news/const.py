"""Constants for Local News & Alerts."""
from __future__ import annotations

DOMAIN = "local_news"

CONF_POSTCODE = "postcode"
CONF_RADIUS = "radius"
CONF_TOWN = "town"
CONF_REGION = "region"
CONF_COUNTRY = "country"
CONF_WARNING_REGION = "warning_region"
CONF_NEWS_QUERY = "news_query"
CONF_NEWS_DAYS = "news_max_age_days"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_TOMTOM_KEY = "tomtom_api_key"
CONF_TICKETMASTER_KEY = "ticketmaster_api_key"

DEFAULT_RADIUS = 10
DEFAULT_NEWS_DAYS = 7
DEFAULT_SCAN_INTERVAL = 15  # minutes
MAX_ITEMS = 20  # items kept in each sensor's attributes

EVENT_NEW_ALERT = f"{DOMAIN}_new_alert"

# Met Office National Severe Weather Warning regions (RSS feed codes)
MET_OFFICE_REGIONS: dict[str, str] = {
    "UK": "Whole UK",
    "os": "Orkney & Shetland",
    "he": "Highlands & Eilean Siar",
    "gr": "Grampian",
    "st": "Strathclyde",
    "ta": "Central, Tayside & Fife",
    "dg": "SW Scotland, Lothian & Borders",
    "ni": "Northern Ireland",
    "wl": "Wales",
    "nw": "North West England",
    "ne": "North East England",
    "yh": "Yorkshire & Humber",
    "wm": "West Midlands",
    "em": "East Midlands",
    "ee": "East of England",
    "sw": "South West England",
    "se": "London & South East England",
}

# postcodes.io "region" / "country" -> best-guess Met Office region
REGION_GUESS: dict[str, str] = {
    "London": "se",
    "South East": "se",
    "South West": "sw",
    "East of England": "ee",
    "East Midlands": "em",
    "West Midlands": "wm",
    "Yorkshire and The Humber": "yh",
    "North East": "ne",
    "North West": "nw",
    "Wales": "wl",
    "Northern Ireland": "ni",
    "Scotland": "st",
}

WARNING_LEVELS = {"none": 0, "yellow": 1, "amber": 2, "red": 3}
