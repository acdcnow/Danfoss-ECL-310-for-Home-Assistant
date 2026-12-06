"""Switch platform for the Danfoss ECL 310.

Some parameters are stored as OFF or ON rather than as a number: the blocking
protection of pump and valve, the optimised stop, the circulation control of the
DHW circuit, the broadcast of the flow setpoint. A switch is the entity that
says what they are, so they are not offered as sliders with two positions.

The registers are read back with the settings group, which the number platform
uses as well, so a toggle follows what the controller holds instead of
remembering what was last written.
"""

from __future__ import annotations

from typing import Any

from modbus_connection import ModbusError

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DanfossCoordinator, DanfossRuntimeData
from .const import DOMAIN, GROUP_CONTROLS
from .device import DanfossEcl310


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switch entities for one config entry."""
    runtime: DanfossRuntimeData = entry.runtime_data

    async_add_entities(
        DanfossSwitch(
            runtime.coordinator(config.get("coordinator", "status")),
            runtime.device,
            config,
            entry,
        )
        for config in runtime.application.switches
    )


class DanfossSwitch(CoordinatorEntity[DanfossCoordinator], SwitchEntity):
    """An OFF/ON parameter held in a holding register."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DanfossCoordinator,
        device: DanfossEcl310,
        config: dict[str, Any],
        entry: ConfigEntry,
    ) -> None:
        """Describe the switch from its entry in ``const.py``."""
        super().__init__(coordinator)
        runtime: DanfossRuntimeData = entry.runtime_data

        self._device = device
        self._address = config["address"]
        self._data_key = config["key"]

        self._attr_name = config["name"]
        self._attr_unique_id = f"{entry.entry_id}_switch_{self._address}"
        self._attr_device_info = runtime.device_info[
            config.get("device_group", GROUP_CONTROLS)
        ]
        self._attr_icon = config.get("icon")

    @property
    def is_on(self) -> bool | None:
        """Return whether the controller holds ON for this parameter."""
        raw = self.coordinator.data.get(self._data_key)
        if raw is None:
            return None
        return raw != 0

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Write ON to the controller."""
        await self._async_write(1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Write OFF to the controller."""
        await self._async_write(0)

    async def _async_write(self, value: int) -> None:
        """Write one of the two states and show it immediately."""
        try:
            await self._device.async_write_value(self._address, value)
        except ModbusError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={
                    "name": self._attr_name or self.entity_id or "switch"
                },
            ) from err

        # Show the new state at once; the next poll confirms what the controller
        # actually took.
        data = dict(self.coordinator.data)
        data[self._data_key] = value
        self.coordinator.async_set_updated_data(data)
