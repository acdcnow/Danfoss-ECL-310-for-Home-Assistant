"""Diagnostics download for the Danfoss ECL 310.

The file lists every register of the application profile with the value the
controller returned. That is what a question about a wrong scale or a missing
parameter needs, and what a new application profile starts from. Nothing is read
from the controller for it; the values are those of the last poll.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from homeassistant.components.diagnostics import REDACTED, async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .const import CONF_APPLICATION, DEFAULT_APPLICATION

if TYPE_CHECKING:
    from . import DanfossConfigEntry, DanfossCoordinator

#: The name is chosen by the user and may say where the controller is installed.
TO_REDACT: Final[frozenset[str]] = frozenset({CONF_HOST, "name"})

#: Registers that identify one particular controller.
REDACTED_REGISTERS: Final[frozenset[str]] = frozenset({"system_serial_number"})


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: DanfossConfigEntry
) -> dict[str, Any]:
    """Return the diagnostics of one controller."""
    runtime = entry.runtime_data
    groups = {
        "status": runtime.status,
        "temperature": runtime.temperature,
        "settings": runtime.settings,
        "alarms": runtime.alarms,
    }
    if runtime.schedule is not None:
        groups["schedule"] = runtime.schedule

    return {
        "application": entry.data.get(CONF_APPLICATION, DEFAULT_APPLICATION),
        "entry": async_redact_data(entry.data, TO_REDACT),
        "groups": {name: _describe(group) for name, group in groups.items()},
    }


def _describe(coordinator: DanfossCoordinator) -> dict[str, Any]:
    """Return the state of one polling group and the raw value of its registers."""
    data = coordinator.data or {}
    interval = coordinator.update_interval
    return {
        "last_update_success": coordinator.last_update_success,
        "interval": None if interval is None else interval.total_seconds(),
        "registers": [
            {
                "address": ref.address,
                "space": ref.space,
                "key": ref.key,
                "raw": _raw(ref.key, data.get(ref.key)),
            }
            for ref in sorted(coordinator.refs, key=lambda ref: ref.address)
        ],
    }


def _raw(key: str, value: int | None) -> int | str | None:
    """Return the value unless it identifies the controller."""
    return REDACTED if value is not None and key in REDACTED_REGISTERS else value
