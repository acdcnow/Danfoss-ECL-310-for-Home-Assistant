"""Sensor platform for the Danfoss ECL 310."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DanfossCoordinator, DanfossRuntimeData
from .const import (
    GROUP_CONFIGURATION,
    SCHEDULE_DAYS,
    device_group_for_sensor,
    schedule_period_keys,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors for one config entry."""
    runtime: DanfossRuntimeData = entry.runtime_data

    entities = [
        DanfossSensor(
            runtime.coordinator(group),
            config,
            entry,
            device_group_for_sensor(config),
        )
        for group, configs, _ in runtime.application.sensor_groups
        for config in configs
    ]
    entities.extend(
        DanfossMovementSensor(runtime.status, name, opening, closing, entry, group)
        for name, opening, closing, group in runtime.application.movement_sensors
    )
    if runtime.schedule is not None:
        entities.extend(
            DanfossScheduleSensor(runtime.schedule, label, circuit, day, entry)
            for label, circuit in runtime.application.schedules
            for day in range(len(SCHEDULE_DAYS))
        )

    async_add_entities(entities)


class DanfossSensor(CoordinatorEntity[DanfossCoordinator], SensorEntity):
    """A register-backed sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DanfossCoordinator,
        config: dict[str, Any],
        entry: ConfigEntry,
        device_group: str,
    ) -> None:
        """Describe the sensor from its entry in ``const.py``."""
        super().__init__(coordinator)
        runtime: DanfossRuntimeData = entry.runtime_data

        self._config = config
        self._key = config["key"]
        self._scale = config.get("scale", 1)

        self._attr_name = config["name"]
        self._attr_unique_id = f"{entry.entry_id}_{self._key}"
        self._attr_device_info = runtime.device_info[device_group]
        self._attr_device_class = config.get("device_class")
        self._attr_state_class = config.get("state_class")
        self._attr_native_unit_of_measurement = config.get("unit")
        self._attr_icon = config.get("icon")
        self._attr_translation_key = config.get("trans_key")
        self._attr_suggested_display_precision = config.get("precision")
        self._attr_entity_category = config.get("entity_category")
        self._attr_entity_registry_enabled_default = config.get(
            "enabled_default", True
        )

    @property
    def native_value(self) -> Any:
        """Return the register value, scaled and decoded."""
        raw = self.coordinator.data.get(self._key)
        if raw is None:
            return None

        if (value_fn := self._config.get("value_fn")) is not None:
            return value_fn(raw)

        value: int | float = raw * self._scale if self._scale != 1 else raw

        if self._attr_translation_key is not None:
            # The state translations are keyed by the plain status code
            # ("0", "1", ...), so an integral float must not become "0.0".
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            return str(value)

        return value


def _format_time_of_day(value: int) -> str:
    """Turn the HHMM value the controller stores into ``HH:MM``."""
    hours, minutes = divmod(value, 100)
    return f"{hours:02d}:{minutes:02d}"


class DanfossScheduleSensor(CoordinatorEntity[DanfossCoordinator], SensorEntity):
    """One weekday of a circuit's weekly program.

    The three comfort periods of a weekday share a sensor: six entities per day
    would bury the rest of the device, and the periods are what a template or a
    dashboard wants to show anyway.
    """

    _attr_has_entity_name = True
    _attr_icon = "mdi:calendar-clock"

    def __init__(
        self,
        coordinator: DanfossCoordinator,
        label: str,
        circuit: int,
        day: int,
        entry: ConfigEntry,
    ) -> None:
        """Set up the sensor for one weekday."""
        super().__init__(coordinator)
        runtime: DanfossRuntimeData = entry.runtime_data

        self._keys = schedule_period_keys(circuit, day)

        self._attr_name = f"Schedule: {label} {SCHEDULE_DAYS[day]}"
        self._attr_unique_id = f"{entry.entry_id}_sched_c{circuit}_d{day}"
        self._attr_device_info = runtime.device_info[GROUP_CONFIGURATION]

    def _periods(self) -> list[str] | None:
        """Return one entry per period, ``off`` where none is programmed."""
        periods: list[str] = []
        for start_key, stop_key in self._keys:
            start = self.coordinator.data.get(start_key)
            stop = self.coordinator.data.get(stop_key)
            if start is None or stop is None:
                return None
            # An unused period carries the same start and stop, and a controller
            # that leaves it at the end of the day starts it at 2400.
            if start == stop or start == 2400:
                periods.append("off")
            else:
                periods.append(
                    f"{_format_time_of_day(start)}-{_format_time_of_day(stop)}"
                )
        return periods

    @property
    def native_value(self) -> str | None:
        """Return the programmed periods of the day."""
        periods = self._periods()
        if periods is None:
            return None
        active = [period for period in periods if period != "off"]
        return ", ".join(active) if active else "off"

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Return every period separately, including the unused ones."""
        periods = self._periods()
        if periods is None:
            return None
        return {
            f"period_{number}": period for number, period in enumerate(periods, 1)
        }


class DanfossMovementSensor(CoordinatorEntity[DanfossCoordinator], SensorEntity):
    """Valve travel, derived from the opening and closing status registers."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["opening", "closing", "stop"]
    _attr_translation_key = "movement_state"

    def __init__(
        self,
        coordinator: DanfossCoordinator,
        name: str,
        opening_key: str,
        closing_key: str,
        entry: ConfigEntry,
        device_group: str,
    ) -> None:
        """Set up the sensor from its two status registers."""
        super().__init__(coordinator)
        runtime: DanfossRuntimeData = entry.runtime_data

        self._opening_key = opening_key
        self._closing_key = closing_key

        self._attr_name = name
        self._attr_unique_id = f"{entry.entry_id}_move_{opening_key}"
        self._attr_device_info = runtime.device_info[device_group]

    @property
    def native_value(self) -> str:
        """Return where the valve is currently travelling."""
        if self.coordinator.data.get(self._opening_key) == 1:
            return "opening"
        if self.coordinator.data.get(self._closing_key) == 1:
            return "closing"
        return "stop"