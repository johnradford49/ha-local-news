"""Data update coordinator for Local News & Alerts."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import api
from .const import (
    CONF_NEWS_DAYS,
    CONF_NEWS_QUERY,
    CONF_POSTCODE,
    CONF_RADIUS,
    CONF_REGION,
    CONF_SCAN_INTERVAL,
    CONF_TICKETMASTER_KEY,
    CONF_TOMTOM_KEY,
    CONF_TOWN,
    CONF_WARNING_REGION,
    DEFAULT_NEWS_DAYS,
    DEFAULT_RADIUS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_NEW_ALERT,
)

_LOGGER = logging.getLogger(__name__)

type LocalNewsConfigEntry = ConfigEntry["LocalNewsCoordinator"]


def merged_config(entry: ConfigEntry) -> dict[str, Any]:
    return {**entry.data, **entry.options}


def has_travel(cfg: dict[str, Any]) -> bool:
    return bool(cfg.get(CONF_TOMTOM_KEY)) or cfg.get(CONF_REGION) == "London"


def has_events(cfg: dict[str, Any]) -> bool:
    return bool(cfg.get(CONF_TICKETMASTER_KEY))


class LocalNewsCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetches every source in parallel; one failing source doesn't break the rest."""

    config_entry: LocalNewsConfigEntry

    def __init__(self, hass: HomeAssistant, entry: LocalNewsConfigEntry) -> None:
        cfg = merged_config(entry)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {cfg[CONF_POSTCODE]}",
            update_interval=timedelta(
                minutes=int(cfg.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
            ),
        )
        self._seen_alerts: set[str] | None = None

    async def _fetch_travel(self, session, cfg, lat, lon, radius) -> list[dict]:
        jobs = []
        if cfg.get(CONF_TOMTOM_KEY):
            jobs.append(api.fetch_tomtom(session, cfg[CONF_TOMTOM_KEY], lat, lon, radius))
        if cfg.get(CONF_REGION) == "London":
            jobs.append(api.fetch_tfl(session))
        results = await asyncio.gather(*jobs, return_exceptions=True)
        items: list[dict] = []
        errors = [r for r in results if isinstance(r, BaseException)]
        for r in results:
            if not isinstance(r, BaseException):
                items.extend(r)
        if errors and len(errors) == len(results):
            raise errors[0]
        for e in errors:
            _LOGGER.warning("Travel source failed: %s", e)
        return items

    async def _async_update_data(self) -> dict[str, Any]:
        cfg = merged_config(self.config_entry)
        session = async_get_clientsession(self.hass)
        lat, lon = cfg[CONF_LATITUDE], cfg[CONF_LONGITUDE]
        radius = float(cfg.get(CONF_RADIUS, DEFAULT_RADIUS))
        news_days = int(cfg.get(CONF_NEWS_DAYS, DEFAULT_NEWS_DAYS))
        query = (cfg.get(CONF_NEWS_QUERY) or "").strip() or f'"{cfg.get(CONF_TOWN)}"'

        jobs: dict[str, Any] = {
            "news": api.fetch_news(session, query, news_days),
            "weather_warnings": api.fetch_weather_warnings(
                session, cfg.get(CONF_WARNING_REGION, "UK")
            ),
            "flood_warnings": api.fetch_flood_warnings(session, lat, lon, radius),
        }
        if has_travel(cfg):
            jobs["travel"] = self._fetch_travel(session, cfg, lat, lon, radius)
        if has_events(cfg):
            jobs["events"] = api.fetch_events(
                session, cfg[CONF_TICKETMASTER_KEY], lat, lon, radius
            )

        results = await asyncio.gather(*jobs.values(), return_exceptions=True)

        data: dict[str, Any] = dict(self.data or {})
        errors: dict[str, str] = {}
        for key, result in zip(jobs, results):
            if isinstance(result, BaseException):
                errors[key] = f"{type(result).__name__}: {result}"
                _LOGGER.warning("Local news source '%s' failed: %s", key, result)
                data.setdefault(key, [])  # keep last good data if we have it
            else:
                data[key] = result

        if len(errors) == len(jobs):
            raise UpdateFailed(f"All sources failed: {errors}")

        data["errors"] = errors
        data["last_updated"] = dt_util.utcnow().isoformat()
        self._fire_new_alerts(data, cfg)
        return data

    def _fire_new_alerts(self, data: dict[str, Any], cfg: dict[str, Any]) -> None:
        """Fire `local_news_new_alert` for warnings not seen before (for automations)."""
        current: dict[str, tuple[str, dict]] = {}
        for kind in ("weather_warnings", "flood_warnings"):
            for item in data.get(kind) or []:
                current[f"{kind}|{item.get('title')}|{item.get('published') or item.get('raised')}"] = (kind, item)
        for item in data.get("travel") or []:
            if item.get("severity") in ("major", "Severe Delays", "Suspended", "Part Suspended", "Planned Closure"):
                current[f"travel|{item.get('title')}"] = ("travel", item)

        if self._seen_alerts is not None:  # don't fire on startup
            for key, (kind, item) in current.items():
                if key not in self._seen_alerts:
                    self.hass.bus.async_fire(
                        EVENT_NEW_ALERT,
                        {"postcode": cfg[CONF_POSTCODE], "category": kind, **item},
                    )
        self._seen_alerts = set(current)
