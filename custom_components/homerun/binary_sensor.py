"""Binary sensors for CS106 litter boxes and PF20 feeders."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import FeederState, LitterBoxState
from .coordinator import HomerunConfigEntry, HomerunCoordinator
from .entity import HomerunEntity


def _not(value: bool | None) -> bool | None:
    return None if value is None else not value


@dataclass(frozen=True, kw_only=True)
class HomerunBinaryDescription(BinarySensorEntityDescription):
    value: Callable[[LitterBoxState | FeederState], bool | None]


BINARY_SENSORS: tuple[HomerunBinaryDescription, ...] = (
    HomerunBinaryDescription(
        key="online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda st: st.online,
    ),
    HomerunBinaryDescription(
        key="waste_bin_full",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda st: _not(st.margin.waste_bin_ok) if st.margin else None,
    ),
    HomerunBinaryDescription(
        key="litter_reservoir_low",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda st: _not(st.margin.refill_bucket_ok) if st.margin else None,
    ),
    HomerunBinaryDescription(
        key="drum_litter_low",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda st: _not(st.margin.drum_litter_ok) if st.margin else None,
    ),
    HomerunBinaryDescription(
        key="has_fault",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda st: bool(st.faults),
    ),
)

FEEDER_BINARY_SENSORS: tuple[HomerunBinaryDescription, ...] = (
    HomerunBinaryDescription(
        key="online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda st: st.online,
    ),
    HomerunBinaryDescription(
        key="power_connected",
        device_class=BinarySensorDeviceClass.PLUG,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda st: st.power_connected,
    ),
    HomerunBinaryDescription(
        key="battery_present",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda st: st.battery_present,
    ),
    HomerunBinaryDescription(
        key="food_low",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda st: st.food_low,
    ),
    HomerunBinaryDescription(
        key="feed_outlet_blocked",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda st: st.feed_outlet_blocked,
    ),
    HomerunBinaryDescription(
        key="desiccant_expired",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda st: st.desiccant_expired,
    ),
    HomerunBinaryDescription(
        key="has_fault",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda st: bool(st.faults),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: HomerunConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities: list[HomerunBinarySensor] = []
    for serial, dev in coordinator.devices.items():
        descs = FEEDER_BINARY_SENSORS if dev.is_feeder else BINARY_SENSORS
        entities.extend(HomerunBinarySensor(coordinator, serial, desc) for desc in descs)
    async_add_entities(entities)


class HomerunBinarySensor(HomerunEntity, BinarySensorEntity):
    entity_description: HomerunBinaryDescription

    def __init__(self, coordinator: HomerunCoordinator, serial: str, desc: HomerunBinaryDescription) -> None:
        super().__init__(coordinator, serial, desc.key)
        self.entity_description = desc

    @property
    def is_on(self) -> bool | None:
        st = self.state_data
        return self.entity_description.value(st) if st else None
