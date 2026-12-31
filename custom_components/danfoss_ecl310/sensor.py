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
    device_group_for_sensor,
    schedule_entity_name,
    schedule_period_keys,
)
from .entity import DanfossEntity
from .weekly import describe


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
            for day in range(len(runtime.application.schedule_days))
        )

    async_add_entities(entities)


class DanfossSensor(DanfossEntity, CoordinatorEntity[DanfossCoordinator], SensorEntity):
    """A register-backed sensor."""

    def __init__(
        self,
        coordinator: DanfossCoordinator,
        config: dict[str, Any],
        entry: ConfigEntry,
        device_group: str,
    ) -> None:
        """Describe the sensor from its entry in ``const.py``."""
        super().__init__(coordinator)

        self._config = config
        self._key = config["key"]
        self._scale = config.get("scale", 1)
        #: A status code is shown through the state translations.
        self._is_code = config.get("trans_key") is not None

        self._identify("sensor", entry, device_group, config["name"])
        self._attr_unique_id = f"{entry.entry_id}_{self._key}"
        self._attr_device_class = config.get("device_class")
        self._attr_state_class = config.get("state_class")
        self._attr_native_unit_of_measurement = config.get("unit")
        self._attr_icon = config.get("icon")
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

        if self._is_code:
            # The state translations are keyed by the plain status code
            # ("0", "1", ...), so an integral float must not become "0.0".
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            return str(value)

        return value


class DanfossScheduleSensor(
    DanfossEntity, CoordinatorEntity[DanfossCoordinator], SensorEntity
):
    """One weekday of a circuit's weekly program.

    The three comfort periods of a weekday share a sensor: six entities per day
    would bury the rest of the device, and the periods are what a template or a
    dashboard wants to show anyway.
    """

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

        application = runtime.application
        self._identify(
            "sensor",
            entry,
            application.schedule_groups.get(circuit, GROUP_CONFIGURATION),
            schedule_entity_name("Schedule:", label, application.schedule_days[day]),
        )
        self._attr_unique_id = f"{entry.entry_id}_sched_c{circuit}_d{day}"

    def _periods(self) -> list[str] | None:
        """Return one entry per period, ``off`` where none is programmed."""
        periods: list[str] = []
        for start_key, stop_key in self._keys:
            start = self.coordinator.data.get(start_key)
            stop = self.coordinator.data.get(stop_key)
            if start is None or stop is None:
                return None
            periods.append(describe(start, stop))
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


class DanfossMovementSensor(
    DanfossEntity, CoordinatorEntity[DanfossCoordinator], SensorEntity
):
    """Valve travel, derived from the opening and closing status registers."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["opening", "closing", "stop"]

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

        self._opening_key = opening_key
        self._closing_key = closing_key

        self._identify("sensor", entry, device_group, name)
        self._attr_unique_id = f"{entry.entry_id}_move_{opening_key}"

    @property
    def native_value(self) -> str:
        """Return where the valve is currently travelling."""
        if self.coordinator.data.get(self._opening_key) == 1:
            return "opening"
        if self.coordinator.data.get(self._closing_key) == 1:
            return "closing"
        return "stop"