"""Services for the Danfoss ECL 310.

A week of the weekly program is forty-two cells, and typing them one at a time
is tedious. Home Assistant already has a weekly editor - the ``schedule``
helper - so this service copies the timetable of one helper into a circuit of
the controller. The helper holds at most one state per moment, the controller
holds three comfort periods per day, which is the limit the service enforces.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import time as dt_time
import logging
from typing import TYPE_CHECKING, Any, Final

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceNotFound,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .const import (
    DOMAIN,
    SCHEDULE_CIRCUITS,
    SCHEDULE_PERIODS,
    schedule_period_keys,
    schedule_register,
)
from .weekly import MIDNIGHT, canonical_period, describe, to_hhmm

if TYPE_CHECKING:
    from . import DanfossCoordinator, DanfossRuntimeData
    from .device import DanfossEcl310

_LOGGER = logging.getLogger(__name__)

ATTR_SOURCE: Final = "source"
ATTR_CIRCUIT: Final = "circuit"
ATTR_DRY_RUN: Final = "dry_run"
ATTR_DEVICE_ID: Final = "device_id"

SERVICE_IMPORT_PROGRAM: Final = "import_weekly_program"

#: The domain the timetable is read from. The helper is a separate integration,
#: so its service is addressed by name rather than imported.
SCHEDULE_DOMAIN: Final = "schedule"
SCHEDULE_GET_SCHEDULE: Final = "get_schedule"

IMPORT_SCHEMA: Final = vol.Schema(
    {
        vol.Required(ATTR_SOURCE): cv.entity_id,
        vol.Optional(ATTR_CIRCUIT, default=SCHEDULE_CIRCUITS[0][1]): vol.All(
            vol.Coerce(int), vol.In([circuit for _label, circuit in SCHEDULE_CIRCUITS])
        ),
        vol.Optional(ATTR_DRY_RUN, default=False): cv.boolean,
        vol.Optional(ATTR_DEVICE_ID): vol.Any(
            cv.string, vol.All(cv.ensure_list, [cv.string])
        ),
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the services of this integration once per Home Assistant run."""
    if hass.services.has_service(DOMAIN, SERVICE_IMPORT_PROGRAM):
        return

    hass.services.async_register(
        DOMAIN,
        SERVICE_IMPORT_PROGRAM,
        _async_import_program,
        schema=IMPORT_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )


async def _async_import_program(call: ServiceCall) -> ServiceResponse:
    """Write the timetable of a schedule helper into one circuit."""
    entry = _async_entry(call)
    runtime: DanfossRuntimeData = entry.runtime_data
    coordinator = runtime.schedule
    if coordinator is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="schedule_missing"
        )

    source: str = call.data[ATTR_SOURCE]
    circuit: int = call.data[ATTR_CIRCUIT]
    if circuit not in {number for _label, number in runtime.application.schedules}:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="schedule_circuit",
            translation_placeholders={"circuit": str(circuit)},
        )

    days = runtime.application.schedule_days
    plan = _plan(await _async_timetable(call.hass, source), days)
    _log_overlaps(circuit, plan, days)

    dry_run: bool = call.data[ATTR_DRY_RUN]
    written = 0
    if not dry_run:
        try:
            written = await _async_write(runtime.device, coordinator, circuit, plan)
        except HomeAssistantError:
            raise
        except Exception as err:  # noqa: BLE001 - a failed write must name the period
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"name": f"{source} (circuit {circuit})"},
            ) from err
        finally:
            # A write can stop half-way through the plan: re-read what is
            # actually stored instead of leaving the table on the old values.
            await coordinator.async_request_refresh()

    return {
        "circuit": circuit,
        "dry_run": dry_run,
        "registers_written": written,
        "program": {
            days[day]: [describe(start, stop) for start, stop in pairs]
            for day, pairs in plan.items()
        },
    }


def _async_entry(call: ServiceCall) -> ConfigEntry:
    """Return the controller the call was addressed to."""
    hass = call.hass
    device_ids = call.data.get(ATTR_DEVICE_ID)
    if isinstance(device_ids, str):
        device_ids = [device_ids]

    if device_ids:
        registry = dr.async_get(hass)
        for device_id in device_ids:
            device = registry.async_get(device_id)
            for entry_id in (device.config_entries if device else ()):
                entry = hass.config_entries.async_get_entry(entry_id)
                if entry is not None and entry.domain == DOMAIN:
                    return entry
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="controller_required"
        )

    entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    if len(entries) == 1:
        return entries[0]
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="controller_required"
    )


async def _async_timetable(hass: HomeAssistant, source: str) -> Mapping[str, Any]:
    """Return the timetable of a schedule helper.

    The helper exposes it through ``schedule.get_schedule``, which answers with
    one list of ``from``/``to`` ranges per weekday.
    """
    if hass.states.get(source) is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="schedule_source",
            translation_placeholders={"source": source},
        )

    try:
        response = await hass.services.async_call(
            SCHEDULE_DOMAIN,
            SCHEDULE_GET_SCHEDULE,
            {"entity_id": source},
            blocking=True,
            return_response=True,
        )
    except (ServiceNotFound, HomeAssistantError) as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="schedule_source",
            translation_placeholders={"source": source},
        ) from err

    timetable = response.get(source) if isinstance(response, Mapping) else None
    if not isinstance(timetable, Mapping):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="schedule_source",
            translation_placeholders={"source": source},
        )
    return timetable


def _plan(
    timetable: Mapping[str, Any], days: Sequence[str]
) -> dict[int, list[tuple[int, int]]]:
    """Turn a helper timetable into three periods per weekday."""
    plan: dict[int, list[tuple[int, int]]] = {}
    for day, day_name in enumerate(days):
        ranges = timetable.get(day_name.lower()) or []
        if len(ranges) > SCHEDULE_PERIODS:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="schedule_periods",
                translation_placeholders={
                    "day": day_name,
                    "count": str(len(ranges)),
                    "periods": str(SCHEDULE_PERIODS),
                },
            )

        pairs: list[tuple[int, int]] = []
        for period in ranges:
            try:
                pairs.append(
                    canonical_period(
                        _hhmm(period.get("from")),
                        _hhmm(period.get("to")),
                    )
                )
            except ValueError as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="schedule_order",
                ) from err
        pairs.sort()
        pairs.extend([(MIDNIGHT, MIDNIGHT)] * (SCHEDULE_PERIODS - len(pairs)))
        plan[day] = pairs
    return plan


def _hhmm(value: Any) -> int:
    """Return the HHMM value of a time or a ``HH:MM:SS`` string."""
    if isinstance(value, dt_time):
        return to_hhmm(value)
    if isinstance(value, str) and ":" in value:
        hours, minutes = value.split(":")[:2]
        return int(hours) * 100 + int(minutes)
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="schedule_source",
        translation_placeholders={"source": str(value)},
    )


async def _async_write(
    device: DanfossEcl310,
    coordinator: DanfossCoordinator,
    circuit: int,
    plan: Mapping[int, Sequence[tuple[int, int]]],
) -> int:
    """Write the plan, skipping the registers that already hold the value."""
    current = coordinator.data or {}
    written = 0
    for day, pairs in plan.items():
        for period, (start, stop) in enumerate(pairs, start=1):
            register = schedule_register(circuit, day, period, stop=False)
            start_key, stop_key = schedule_period_keys(circuit, day)[period - 1]
            for key, address, value in (
                (start_key, register, start),
                (stop_key, register + 1, stop),
            ):
                if current.get(key) == value:
                    continue
                await device.async_write_value(address, value)
                written += 1
    return written


def _log_overlaps(
    circuit: int, plan: Mapping[int, Sequence[tuple[int, int]]], days: Sequence[str]
) -> None:
    """Warn about periods that share a moment of the day."""
    for day, pairs in plan.items():
        ordered = [pair for pair in pairs if not pair[0] == pair[1]]
        for (start, stop), (next_start, _next_stop) in zip(ordered, ordered[1:]):
            if next_start < stop:
                _LOGGER.warning(
                    "Circuit %s %s: the period %s overlaps %s-%s",
                    circuit,
                    days[day],
                    describe(start, stop),
                    describe(next_start, _next_stop),
                )
