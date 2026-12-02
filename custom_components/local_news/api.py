"""Data source clients for Local News & Alerts.

Every source has a pure ``parse_*`` function (easy to test) and an async
``fetch_*`` wrapper that does the HTTP request.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import logging
import math
import re
from typing import Any
import xml.etree.ElementTree as ET

import aiohttp

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=20)
HEADERS = {"User-Agent": "HomeAssistant-LocalNews/0.1"}


class LocalNewsError(Exception):
    """Base error."""


class InvalidPostcode(LocalNewsError):
    """Postcode could not be found."""


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _rfc822(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


async def _get(
    session: aiohttp.ClientSession,
    url: str,
    params: dict[str, Any] | None = None,
    as_json: bool = True,
) -> Any:
    async with session.get(url, params=params, headers=HEADERS, timeout=TIMEOUT) as resp:
        resp.raise_for_status()
        if as_json:
            return await resp.json(content_type=None)
        return await resp.text()


# --------------------------------------------------------------------------- #
# Postcode lookup  (postcodes.io – free, no key)
# --------------------------------------------------------------------------- #
async def lookup_postcode(session: aiohttp.ClientSession, postcode: str) -> dict[str, Any]:
    """Resolve a full postcode (SW1A 1AA) or outcode (SW1A) to a location."""
    pc = re.sub(r"\s+", "", postcode or "").upper()
    if not re.fullmatch(r"[A-Z0-9]{2,7}", pc):
        raise InvalidPostcode(postcode)

    for path in (f"postcodes/{pc}", f"outcodes/{pc}"):
        async with session.get(
            f"https://api.postcodes.io/{path}", headers=HEADERS, timeout=TIMEOUT
        ) as resp:
            if resp.status == 404:
                continue
            resp.raise_for_status()
            result = (await resp.json(content_type=None))["result"]

        def first(value: Any) -> Any:
            if isinstance(value, list):
                return value[0] if value else None
            return value

        return {
            "postcode": result.get("postcode") or result.get("outcode") or pc,
            "latitude": result["latitude"],
            "longitude": result["longitude"],
            "town": first(result.get("admin_district")),
            "region": first(result.get("region")),
            "country": first(result.get("country")),
        }
    raise InvalidPostcode(postcode)


# --------------------------------------------------------------------------- #
# News  (Google News RSS search – free, no key)
# --------------------------------------------------------------------------- #
def parse_news_rss(
    text: str, limit: int = 20, max_age_days: int | None = None
) -> list[dict[str, Any]]:
    root = ET.fromstring(text)
    cutoff = (
        datetime.now(timezone.utc) - timedelta(days=max_age_days) if max_age_days else None
    )
    items: list[tuple[datetime | None, dict[str, Any]]] = []
    seen: set[str] = set()
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        source = (item.findtext("source") or "").strip()
        if source and title.endswith(f" - {source}"):
            title = title[: -(len(source) + 3)]
        if not title or title.lower() in seen:
            continue
        seen.add(title.lower())
        published = _rfc822(item.findtext("pubDate"))
        if cutoff and (published is None or published < cutoff):
            continue
        items.append(
            (
                published,
                {
                    "title": title,
                    "source": source,
                    "link": item.findtext("link"),
                    "published": _iso(published),
                },
            )
        )
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    items.sort(key=lambda x: x[0] or epoch, reverse=True)
    return [i for _, i in items[:limit]]


async def fetch_news(
    session: aiohttp.ClientSession, query: str, max_age_days: int = 7
) -> list[dict[str, Any]]:
    if "when:" not in query:
        query = f"{query} when:{max_age_days}d"
    text = await _get(
        session,
        "https://news.google.com/rss/search",
        params={"q": query, "hl": "en-GB", "gl": "GB", "ceid": "GB:en"},
        as_json=False,
    )
    return parse_news_rss(text, max_age_days=max_age_days)


# --------------------------------------------------------------------------- #
# Weather warnings  (Met Office NSWWS RSS – free, no key)
# --------------------------------------------------------------------------- #
_LEVEL_RE = re.compile(r"\b(yellow|amber|red)\b", re.I)
_TYPE_RE = re.compile(r"warning of (.+?)(?: affecting| for |$)", re.I)


def parse_metoffice_rss(text: str) -> list[dict[str, Any]]:
    root = ET.fromstring(text)
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        desc = (item.findtext("description") or "").strip()
        level = _LEVEL_RE.search(title)
        wtype = _TYPE_RE.search(title)
        out.append(
            {
                "title": title,
                "level": level.group(1).lower() if level else "unknown",
                "type": wtype.group(1).strip().lower() if wtype else None,
                "description": re.sub(r"<[^>]+>", "", desc),
                "link": item.findtext("link"),
                "published": _iso(_rfc822(item.findtext("pubDate"))),
            }
        )
    order = {"red": 3, "amber": 2, "yellow": 1}
    out.sort(key=lambda w: order.get(w["level"], 0), reverse=True)
    return out


async def fetch_weather_warnings(
    session: aiohttp.ClientSession, region: str
) -> list[dict[str, Any]]:
    text = await _get(
        session,
        f"https://www.metoffice.gov.uk/public/data/PWSCache/WarningsRSS/Region/{region}",
        as_json=False,
    )
    return parse_metoffice_rss(text)


# --------------------------------------------------------------------------- #
# Flood warnings  (Environment Agency – England only, free, no key)
# --------------------------------------------------------------------------- #
def parse_floods(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for item in data.get("items", []):
        level = item.get("severityLevel")
        if level == 4:  # "warning no longer in force"
            continue
        area = item.get("floodArea") or {}
        out.append(
            {
                "title": f"{item.get('severity', 'Flood alert')}: {item.get('description', '')}".strip(),
                "severity": item.get("severity"),
                "severity_level": level,  # 1 severe, 2 warning, 3 alert
                "area": item.get("description"),
                "river_or_sea": area.get("riverOrSea"),
                "message": (item.get("message") or "").strip(),
                "raised": item.get("timeRaised"),
                "link": f"https://check-for-flooding.service.gov.uk/target-area/{item.get('floodAreaID')}"
                if item.get("floodAreaID")
                else None,
            }
        )
    out.sort(key=lambda f: f["severity_level"] or 9)
    return out


async def fetch_flood_warnings(
    session: aiohttp.ClientSession, lat: float, lon: float, radius_km: float
) -> list[dict[str, Any]]:
    data = await _get(
        session,
        "https://environment.data.gov.uk/flood-monitoring/id/floods",
        params={"lat": round(lat, 6), "long": round(lon, 6), "dist": radius_km},
    )
    return parse_floods(data)


# --------------------------------------------------------------------------- #
# Road incidents  (TomTom Traffic – free key, 2,500 calls/day)
# --------------------------------------------------------------------------- #
TOMTOM_CATEGORIES = {
    0: "Incident", 1: "Accident", 2: "Fog", 3: "Dangerous conditions", 4: "Rain",
    5: "Ice", 6: "Traffic jam", 7: "Lane closed", 8: "Road closed", 9: "Roadworks",
    10: "Wind", 11: "Flooding", 14: "Broken down vehicle",
}
TOMTOM_MAGNITUDE = {0: "unknown", 1: "minor", 2: "moderate", 3: "major", 4: "undefined"}
TOMTOM_FIELDS = (
    "{incidents{type,geometry{type,coordinates},properties{iconCategory,"
    "magnitudeOfDelay,events{description,code},startTime,endTime,from,to,"
    "length,delay,roadNumbers}}}"
)


def parse_tomtom(
    data: dict[str, Any], lat: float, lon: float, radius_km: float
) -> list[dict[str, Any]]:
    out = []
    for inc in data.get("incidents", []):
        props = inc.get("properties") or {}
        geom = inc.get("geometry") or {}
        coords = geom.get("coordinates") or []
        points = [coords] if geom.get("type") == "Point" else coords
        try:
            dist = min(haversine_km(lat, lon, p[1], p[0]) for p in points)
        except (ValueError, IndexError, TypeError):
            continue
        if dist > radius_km:
            continue
        category = TOMTOM_CATEGORIES.get(props.get("iconCategory"), "Incident")
        roads = ", ".join(props.get("roadNumbers") or [])
        where = f" on {roads}" if roads else ""
        if props.get("from") and props.get("to"):
            where += f" ({props['from']} → {props['to']})"
        magnitude = props.get("magnitudeOfDelay") or 0
        out.append(
            {
                "kind": "road",
                "title": f"{category}{where}",
                "category": category,
                "description": "; ".join(
                    e.get("description", "") for e in props.get("events") or []
                ),
                "severity": TOMTOM_MAGNITUDE.get(magnitude, "unknown"),
                "_rank": magnitude if magnitude != 4 else 0,
                "delay_minutes": round((props.get("delay") or 0) / 60),
                "distance_km": round(dist, 1),
                "start": props.get("startTime"),
                "end": props.get("endTime"),
            }
        )
    out.sort(key=lambda i: (-i["_rank"], i["distance_km"]))
    for i in out:
        i.pop("_rank")
    return out


async def fetch_tomtom(
    session: aiohttp.ClientSession, key: str, lat: float, lon: float, radius_km: float
) -> list[dict[str, Any]]:
    # TomTom limits bbox area to 10,000 km² -> keep half-side <= 49 km
    r = min(radius_km, 49)
    dlat = r / 111.0
    dlon = r / (111.0 * max(math.cos(math.radians(lat)), 0.1))
    data = await _get(
        session,
        "https://api.tomtom.com/traffic/services/5/incidentDetails",
        params={
            "key": key,
            "bbox": f"{lon - dlon:.5f},{lat - dlat:.5f},{lon + dlon:.5f},{lat + dlat:.5f}",
            "fields": TOMTOM_FIELDS,
            "language": "en-GB",
            "timeValidityFilter": "present",
        },
    )
    return parse_tomtom(data, lat, lon, radius_km)


# --------------------------------------------------------------------------- #
# London transport  (TfL – free, no key)
# --------------------------------------------------------------------------- #
TFL_OK = {10, 18, 20}  # Good Service, No Issues, Service Closed


def parse_tfl(data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for line in data:
        for status in line.get("lineStatuses", []):
            if status.get("statusSeverity") in TFL_OK:
                continue
            out.append(
                {
                    "kind": "rail",
                    "title": f"{line.get('name')}: {status.get('statusSeverityDescription')}",
                    "category": line.get("modeName"),
                    "description": (status.get("reason") or "").strip(),
                    "severity": status.get("statusSeverityDescription"),
                }
            )
    return out


async def fetch_tfl(session: aiohttp.ClientSession) -> list[dict[str, Any]]:
    data = await _get(
        session,
        "https://api.tfl.gov.uk/Line/Mode/tube,overground,dlr,elizabeth-line,tram/Status",
    )
    return parse_tfl(data)


# --------------------------------------------------------------------------- #
# Events  (Ticketmaster Discovery – free key)
# --------------------------------------------------------------------------- #
def parse_ticketmaster(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for ev in (data.get("_embedded") or {}).get("events", []):
        start = (ev.get("dates") or {}).get("start") or {}
        venue = ((ev.get("_embedded") or {}).get("venues") or [{}])[0]
        cls = (ev.get("classifications") or [{}])[0]
        out.append(
            {
                "title": ev.get("name"),
                "date": start.get("localDate"),
                "time": (start.get("localTime") or "")[:5] or None,
                "venue": venue.get("name"),
                "town": (venue.get("city") or {}).get("name"),
                "category": (cls.get("segment") or {}).get("name"),
                "genre": (cls.get("genre") or {}).get("name"),
                "distance_km": ev.get("distance"),
                "link": ev.get("url"),
            }
        )
    return out


async def fetch_events(
    session: aiohttp.ClientSession, key: str, lat: float, lon: float, radius_km: float
) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = await _get(
        session,
        "https://app.ticketmaster.com/discovery/v2/events.json",
        params={
            "apikey": key,
            "latlong": f"{lat:.5f},{lon:.5f}",
            "radius": max(1, int(radius_km)),
            "unit": "km",
            "startDateTime": now,
            "sort": "date,asc",
            "size": 30,
        },
    )
    return parse_ticketmaster(data)
