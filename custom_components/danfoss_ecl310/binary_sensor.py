"""Binary sensor platform for the Danfoss ECL 310.

The controller sums its 32 alarms up in two registers. One entity says whether
any of them is active and lists their numbers. What a number stands for depends
on the application, so the numbers are shown as the controller reports them.
Alarms are only read; they are cleared on the controller.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DanfossCoordinator, DanfossRuntimeData
from .const import ALARM_NAME, GROUP_DIAGNOSTICS
from .device import active_alarms
from .entity import DanfossEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the alarm indicator for one config entry."""
    runtime: DanfossRuntimeData = entry.runtime_data

    async_add_entities([DanfossAlarmSensor(runtime.alarms, entry)])


class DanfossAlarmSensor(
    DanfossEntity, CoordinatorEntity[DanfossCoordinator], BinarySensorEntity
):
    """Whether the controller reports an alarm."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: DanfossCoordinator, entry: ConfigEntry) -> None:
        """Set up the indicator."""
        super().__init__(coordinator)

        self._identify("binary_sensor", entry, GROUP_DIAGNOSTICS, ALARM_NAME)
        self._attr_unique_id = f"{entry.entry_id}_alarm"

    @property
    def is_on(self) -> bool | None:
        """Return whether at least one alarm is active."""
        alarms = active_alarms(self.coordinator.data)
        return None if alarms is None else bool(alarms)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the numbers of the active alarms."""
        alarms = active_alarms(self.coordinator.data)
        return None if alarms is None else {"active_alarms": alarms}
