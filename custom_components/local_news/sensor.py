"""Sensors for Local News & Alerts."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_POSTCODE, CONF_RADIUS, CONF_TOWN, DOMAIN, MAX_ITEMS, WARNING_LEVELS
from .coordinator import (
    LocalNewsConfigEntry,
    LocalNewsCoordinator,
    has_events,
    has_travel,
    merged_config,
)


def _weather_extra(items: list[dict]) -> dict[str, Any]:
    highest = max(
        (i.get("level", "none") for i in items),
        key=lambda lvl: WARNING_LEVELS.get(lvl, 0),
        default="none",
    )
    return {"highest_level": highest}


def _flood_extra(items: list[dict]) -> dict[str, Any]:
    levels = [i["severity_level"] for i in items if i.get("severity_level")]
    return {"most_severe": min(levels) if levels else None}


def _travel_extra(items: list[dict]) -> dict[str, Any]:
    return {
        "road_incidents": sum(1 for i in items if i.get("kind") == "road"),
        "rail_disruptions": sum(1 for i in items if i.get("kind") == "rail"),
        "total_delay_minutes": sum(i.get("delay_minutes") or 0 for i in items),
    }


@dataclass(frozen=True, kw_only=True)
class LocalNewsSensorDescription(SensorEntityDescription):
    data_key: str
    list_attr: str
    extra: Callable[[list[dict]], dict[str, Any]] = field(default=lambda _: {})
    enabled_fn: Callable[[dict[str, Any]], bool] = field(default=lambda _: True)


SENSORS: tuple[LocalNewsSensorDescription, ...] = (
    LocalNewsSensorDescription(
        key="news", translation_key="news", icon="mdi:newspaper-variant-outline",
        data_key="news", list_attr="articles",
    ),
    LocalNewsSensorDescription(
        key="weather_warnings", translation_key="weather_warnings", icon="mdi:weather-lightning-rainy",
        data_key="weather_warnings", list_attr="warnings", extra=_weather_extra,
    ),
    LocalNewsSensorDescription(
        key="flood_warnings", translation_key="flood_warnings", icon="mdi:home-flood",
        data_key="flood_warnings", list_attr="warnings", extra=_flood_extra,
    ),
    LocalNewsSensorDescription(
        key="travel", translation_key="travel", icon="mdi:car-emergency",
        data_key="travel", list_attr="disruptions", extra=_travel_extra, enabled_fn=has_travel,
    ),
    LocalNewsSensorDescription(
        key="events", translation_key="events", icon="mdi:calendar-star",
        data_key="events", list_attr="events", enabled_fn=has_events,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LocalNewsConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    cfg = merged_config(entry)
    async_add_entities(
        LocalNewsSensor(coordinator, desc) for desc in SENSORS if desc.enabled_fn(cfg)
    )


class LocalNewsSensor(CoordinatorEntity[LocalNewsCoordinator], SensorEntity):
    """Number of items, with the items themselves as attributes."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "items"
    # list attributes can be large – keep them out of the recorder database
    _unrecorded_attributes = frozenset(
        {"articles", "warnings", "disruptions", "events", "latest"}
    )
    entity_description: LocalNewsSensorDescription

    def __init__(self, coordinator: LocalNewsCoordinator, desc: LocalNewsSensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = desc
        entry = coordinator.config_entry
        cfg = merged_config(entry)
        self._attr_unique_id = f"{entry.entry_id}_{desc.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"Local News {cfg[CONF_POSTCODE]}",
            manufacturer="Local News & Alerts",
            model=f"{cfg.get(CONF_TOWN)} · {cfg.get(CONF_RADIUS)} km",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _items(self) -> list[dict]:
        return (self.coordinator.data or {}).get(self.entity_description.data_key) or []

    @property
    def available(self) -> bool:
        return super().available and self.entity_description.data_key in (self.coordinator.data or {})

    @property
    def native_value(self) -> int:
        return len(self._items)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items
        desc = self.entity_description
        data = self.coordinator.data or {}
        return {
            "latest": items[0].get("title") if items else None,
            desc.list_attr: items[:MAX_ITEMS],
            **desc.extra(items),
            "source_error": (data.get("errors") or {}).get(desc.data_key),
            "last_updated": data.get("last_updated"),
        }
