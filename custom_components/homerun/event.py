"""Events: `cat_visit` for litter boxes and `feed_dispensed` for feeders."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import FeederState, LitterBoxState
from .const import EVENT_CAT_VISIT, EVENT_FEED_DISPENSED
from .coordinator import HomerunConfigEntry, HomerunCoordinator
from .entity import HomerunEntity, to_local


async def async_setup_entry(
    hass: HomeAssistant, entry: HomerunConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities: list[HomerunVisitEvent | HomerunFeedEvent] = []
    for serial, dev in coordinator.devices.items():
        if dev.is_feeder:
            entities.append(HomerunFeedEvent(coordinator, serial))
        else:
            entities.append(HomerunVisitEvent(coordinator, serial))
    async_add_entities(entities)


class HomerunVisitEvent(HomerunEntity, EventEntity):
    _attr_event_types = [EVENT_CAT_VISIT]

    def __init__(self, coordinator: HomerunCoordinator, serial: str) -> None:
        super().__init__(coordinator, serial, "cat_visit")
        # Visits already in the cloud when HA starts are history, not new events.
        last = coordinator.last_visit.get(serial)
        self._seen: datetime | None = last.time if last else None

    @callback
    def _handle_coordinator_update(self) -> None:
        st = self.state_data
        fired = False
        if isinstance(st, LitterBoxState):
            # recent_visits includes yesterday's right after midnight. A visit the cloud
            # backfills with a time older than the last one seen is not reported.
            for visit in st.recent_visits:
                if self._seen is None or visit.time > self._seen:
                    self._trigger_event(
                        EVENT_CAT_VISIT,
                        {
                            "time": to_local(visit.time).isoformat(),
                            "weight_kg": round(visit.weight_g / 1000, 3) if visit.weight_g else None,
                            "duration_s": visit.duration_s,
                        },
                    )
                    self._seen = visit.time
                    # One state write per event, so automations see every visit.
                    self.async_write_ha_state()
                    fired = True
        if not fired:
            super()._handle_coordinator_update()


class HomerunFeedEvent(HomerunEntity, EventEntity):
    _attr_event_types = [EVENT_FEED_DISPENSED]

    def __init__(self, coordinator: HomerunCoordinator, serial: str) -> None:
        super().__init__(coordinator, serial, "feed_dispensed")
        st = (coordinator.data or {}).get(serial)
        self._seen_ids: set[int] = set()
        self._seen_time: datetime | None = None
        if isinstance(st, FeederState):
            # Feeds already in the cloud when HA starts are history, not new events.
            self._seen_ids = {e.event_id for e in st.recent_feeds if e.event_id is not None}
            self._seen_time = st.last_feed.time if st.last_feed else None

    @callback
    def _handle_coordinator_update(self) -> None:
        st = self.state_data
        fired = False
        if isinstance(st, FeederState):
            for feed in st.recent_feeds:
                if feed.event_id is not None:
                    is_new = feed.event_id not in self._seen_ids and (
                        self._seen_time is None or feed.time >= self._seen_time
                    )
                else:
                    is_new = self._seen_time is None or feed.time > self._seen_time
                if not is_new:
                    continue
                self._trigger_event(
                    EVENT_FEED_DISPENSED,
                    {
                        "time": to_local(feed.time).isoformat(),
                        "portions": feed.portions,
                        "source": feed.source,
                        "title": feed.title,
                    },
                )
                if feed.event_id is not None:
                    self._seen_ids.add(feed.event_id)
                if self._seen_time is None or feed.time > self._seen_time:
                    self._seen_time = feed.time
                self.async_write_ha_state()
                fired = True
        if not fired:
            super()._handle_coordinator_update()
