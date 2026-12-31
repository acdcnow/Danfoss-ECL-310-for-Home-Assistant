"""Time platform for the Danfoss ECL 310.

The weekly program is a table: seven days, three comfort periods, a start and a
stop for each. Every boundary lives in a register of its own, and a time entity
is the one Home Assistant entity that holds exactly that - a time of day that is
changed in place. Six of them make a row, and a dashboard bends the rows into
the table.
"""

from __future__ import annotations

from datetime import time as dt_time
from typing import Any

from modbus_connection import ModbusError

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DanfossCoordinator, DanfossRuntimeData
from .const import (
    DOMAIN,
    GROUP_CONFIGURATION,
    schedule_period_keys,
    schedule_register,
)
from .device import DanfossEcl310
from .entity import DanfossEntity
from .weekly import MIDNIGHT, canonical_period, to_hhmm, to_time


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the weekly program of one config entry."""
    runtime: DanfossRuntimeData = entry.runtime_data
    if runtime.schedule is None:
        # The application has no weekly program, or the controller never
        # answered its block. Without a value to read back there is nothing an
        # editable cell could show.
        return

    async_add_entities(
        DanfossScheduleTime(runtime.schedule, runtime.device, config, entry)
        for config in runtime.application.schedule_times
    )


class DanfossScheduleTime(
    DanfossEntity, CoordinatorEntity[DanfossCoordinator], TimeEntity
):
    """One start or stop of a comfort period."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: DanfossCoordinator,
        device: DanfossEcl310,
        config: dict[str, Any],
        entry: ConfigEntry,
    ) -> None:
        """Describe the cell from its entry in ``const.py``."""
        super().__init__(coordinator)

        self._device = device
        self._key = config["key"]
        self._part = config["part"]
        self._register = schedule_register(
            config["circuit"], config["day"], config["period"], stop=False
        )
        self._start_key, self._stop_key = schedule_period_keys(
            config["circuit"], config["day"]
        )[config["period"] - 1]

        self._identify(
            "time",
            entry,
            config.get("device_group", GROUP_CONFIGURATION),
            config["name"],
            translation_key=config["translation_key"],
            translation_placeholders={"period": str(config["period"])},
            entity_id=config.get("entity_id"),
        )
        self._attr_unique_id = f"{entry.entry_id}_time_{config['address']}"

    @property
    def native_value(self) -> dt_time | None:
        """Return the boundary as a time of day, midnight for ``2400``."""
        raw = (self.coordinator.data or {}).get(self._key)
        return None if raw is None else to_time(raw)

    async def async_set_value(self, value: dt_time) -> None:
        """Write one boundary and keep the period on the clock."""
        data = self.coordinator.data or {}
        start = data.get(self._start_key)
        stop = data.get(self._stop_key)
        if start is None or stop is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="schedule_unavailable",
            )

        if self._part == "start":
            start = to_hhmm(value)
        else:
            stop = to_hhmm(value)
            if start == MIDNIGHT:
                # The controller marks a cleared period by starting it at 2400.
                # As soon as it gets an end, it starts at midnight.
                start = 0

        try:
            start, stop = canonical_period(start, stop)
        except ValueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="schedule_order",
            ) from err

        await self._async_store(start, stop)

    async def _async_store(self, start: int, stop: int) -> None:
        """Write the two boundaries and show them before the next poll."""
        values = {self._start_key: start, self._stop_key: stop}
        registers = {
            self._start_key: self._register,
            self._stop_key: self._register + 1,
        }
        current = self.coordinator.data or {}

        try:
            for key, value in values.items():
                if current.get(key) != value:
                    await self._device.async_write_value(registers[key], value)
        except ModbusError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"name": self._label},
            ) from err

        self.coordinator.async_set_updated_data({**current, **values})
        # The controller is the authority on the pair, and a write that it
        # clamps shows up now rather than after the next scheduled poll.
        await self.coordinator.async_request_refresh()
