"""The integration inside Home Assistant, talking to a simulated controller."""

from __future__ import annotations

from datetime import time as dt_time
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from modbus_connection import ModbusTimeoutError
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant.typing import ClientSessionGenerator

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.setup import async_setup_component

from simulator import (
    APPLICATION_REGISTERS,
    SERIAL_NUMBER,
    SimulatedEcl310,
    SimulatedNetwork,
)

DOMAIN = "danfoss_ecl310"
HOST = "192.0.2.10"
ALARM = "binary_sensor.ecl_310_diagnostics_alarm"

#: The registers of the weekly program of heating circuit 1.
WEEKLY_PROGRAM = range(3109, 3176)


def _entry(
    hass: HomeAssistant,
    application: str | None = "p330_7",
    unique_id: str = str(SERIAL_NUMBER),
) -> MockConfigEntry:
    data = {"host": HOST, "port": 502, "name": "ECL 310"}
    if application is not None:
        data["application"] = application
    entry = MockConfigEntry(
        domain=DOMAIN, title="ECL 310", data=data, unique_id=unique_id
    )
    entry.add_to_hass(hass)
    return entry


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Let enough time pass for the status and the alarm group."""
    freezer.tick(65)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def _entity_id(hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str):
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert entity_id is not None
    return entity_id


def _states(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, str]:
    """Return the state of every enabled entity of an entry."""
    return {
        entity.entity_id: hass.states.get(entity.entity_id).state
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if entity.disabled_by is None
    }


@pytest.mark.parametrize("application", APPLICATION_REGISTERS)
async def test_every_application_starts_and_stops(
    hass: HomeAssistant, network: SimulatedNetwork, application: str
) -> None:
    controller = network.controllers[HOST] = SimulatedEcl310(application)
    entry = _entry(hass, application)

    await _setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    states = _states(hass, entry)
    assert len(states) > 50
    assert [name for name, state in states.items() if state == "unavailable"] == []
    assert states[ALARM] == "off"
    assert controller.writes == []
    assert not ir.async_get(hass).issues

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert controller.open_connections == 0


async def test_an_entry_without_an_application_is_a247_1(
    hass: HomeAssistant, network: SimulatedNetwork
) -> None:
    network.controllers[HOST] = SimulatedEcl310("a247_1")
    entry = _entry(hass, application=None)

    await _setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.application.key == "a247_1"


async def test_the_alarm_indicator_follows_the_controller(
    hass: HomeAssistant, controller: SimulatedEcl310, freezer: FrozenDateTimeFactory
) -> None:
    await _setup(hass, _entry(hass))
    assert hass.states.get(ALARM).state == "off"
    assert hass.states.get(ALARM).attributes["active_alarms"] == []

    controller.registers[1023] = 0x8000
    controller.registers[1024] = 0x0001
    await _poll(hass, freezer)
    assert hass.states.get(ALARM).state == "on"
    assert hass.states.get(ALARM).attributes["active_alarms"] == [1, 32]

    controller.registers[1023] = controller.registers[1024] = 0
    await _poll(hass, freezer)
    assert hass.states.get(ALARM).state == "off"
    assert controller.writes == []


@pytest.mark.parametrize(
    ("refused", "platform", "key"),
    [
        pytest.param({1023, 1024}, "binary_sensor", "alarm", id="alarms"),
        pytest.param(set(range(3109, 3276)), "time", "time_3109", id="weekly program"),
    ],
)
async def test_an_optional_group_cannot_affect_the_others(
    hass: HomeAssistant,
    controller: SimulatedEcl310,
    refused: set[int],
    platform: str,
    key: str,
) -> None:
    controller.refused = refused
    entry = _entry(hass)

    await _setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(_entity_id(hass, entry, platform, key)).state == (
        "unavailable"
    )
    setpoint = _entity_id(hass, entry, "number", "number_11179")
    assert hass.states.get(setpoint).state != "unavailable"


async def test_setup_is_retried_if_the_controller_is_off(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    controller.error = ModbusTimeoutError()
    entry = _entry(hass)

    await _setup(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert controller.open_connections == 0


async def test_entities_recover_after_an_outage(
    hass: HomeAssistant, controller: SimulatedEcl310, freezer: FrozenDateTimeFactory
) -> None:
    controller.registers[11179] = 210
    entry = _entry(hass)
    await _setup(hass, entry)
    setpoint = _entity_id(hass, entry, "number", "number_11179")
    assert hass.states.get(setpoint).state == "21.0"

    controller.error = ModbusTimeoutError()
    await _poll(hass, freezer)
    assert hass.states.get(setpoint).state == "unavailable"
    # An unreachable controller is neither an alarm nor the all-clear.
    assert hass.states.get(ALARM).state == "unavailable"
    assert entry.state is ConfigEntryState.LOADED

    controller.error = None
    await _poll(hass, freezer)
    assert hass.states.get(setpoint).state == "21.0"
    assert hass.states.get(ALARM).state == "off"


async def test_a_setpoint_is_written(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    controller.registers[11179] = 210
    entry = _entry(hass)
    await _setup(hass, entry)
    setpoint = _entity_id(hass, entry, "number", "number_11179")

    await hass.services.async_call(
        "number", "set_value", {"entity_id": setpoint, "value": 21.5}, blocking=True
    )

    assert controller.writes == [(11179, 215)]
    assert hass.states.get(setpoint).state == "21.5"


async def test_a_failed_write_is_reported_and_changes_nothing(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    controller.registers[11179] = 210
    entry = _entry(hass)
    await _setup(hass, entry)
    setpoint = _entity_id(hass, entry, "number", "number_11179")

    controller.error = ModbusTimeoutError()
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": setpoint, "value": 21.5}, blocking=True
        )

    assert controller.registers[11179] == 210
    assert hass.states.get(setpoint).state == "21.0"


async def test_the_operating_mode_is_written(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    controller.registers[4200] = 1
    entry = _entry(hass)
    await _setup(hass, entry)
    mode = _entity_id(hass, entry, "select", "select_4200")
    assert hass.states.get(mode).state == "schedule"

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": mode, "option": "setback"},
        blocking=True,
    )

    assert controller.writes == [(4200, 3)]
    assert hass.states.get(mode).state == "setback"


async def test_a_weekly_program_cell_is_written(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    controller.registers.update({3109: 600, 3110: 2200})
    entry = _entry(hass)
    await _setup(hass, entry)
    start = _entity_id(hass, entry, "time", "time_3109")
    assert hass.states.get(start).state == "06:00:00"

    async def set_start(value: dt_time) -> None:
        await hass.services.async_call(
            "time", "set_value", {"entity_id": start, "time": value}, blocking=True
        )

    await set_start(dt_time(5, 30))
    assert controller.writes == [(3109, 530)]
    assert hass.states.get(start).state == "05:30:00"

    with pytest.raises(HomeAssistantError):
        await set_start(dt_time(23, 0))
    assert controller.writes == [(3109, 530)]


# The schedule helper keeps a timer for its next change.
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_a_schedule_helper_is_imported(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    assert await async_setup_component(
        hass,
        "schedule",
        {
            "schedule": {
                "heating": {
                    "name": "Heating",
                    "monday": [{"from": "06:00:00", "to": "20:00:00"}],
                }
            }
        },
    )
    entry = _entry(hass)
    await _setup(hass, entry)
    device = next(
        device
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        if (DOMAIN, entry.entry_id) in device.identifiers
    )

    async def import_program(
        dry_run: bool, data: dict[str, Any], target: dict[str, Any] | None
    ) -> dict[str, Any]:
        return await hass.services.async_call(
            DOMAIN,
            "import_weekly_program",
            {"source": "schedule.heating", "circuit": 1, "dry_run": dry_run, **data},
            target=target,
            blocking=True,
            return_response=True,
        )

    plan = await import_program(True, {"device_id": device.id}, None)
    assert plan["program"]["Monday"] == ["06:00-20:00", "off", "off"]
    assert plan["program"]["Tuesday"] == ["off", "off", "off"]
    assert controller.writes == []

    # The form offers the controller as a field; a target still works.
    await import_program(False, {}, {"device_id": device.id})
    assert controller.registers[3109] == 600
    assert controller.registers[3110] == 2000
    assert {address for address, _value in controller.writes} <= set(WEEKLY_PROGRAM)


async def test_another_application_raises_a_repair_issue(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    entry = _entry(hass, "a247_1")
    issue = (DOMAIN, f"application_mismatch_{entry.entry_id}")

    await _setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    placeholders = ir.async_get(hass).issues[issue].translation_placeholders
    assert placeholders == {
        "name": "ECL 310",
        "selected": "A247.1",
        "reported": "P330.7 V03",
    }

    await hass.config_entries.async_remove(entry.entry_id)
    assert issue not in ir.async_get(hass).issues


async def test_an_old_entry_is_identified_by_its_serial_number(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    entry = _entry(hass, unique_id=HOST)

    await _setup(hass, entry)

    assert entry.unique_id == str(SERIAL_NUMBER)


async def test_entity_ids_stay_english_in_every_language(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    hass.config.language = "de"

    await _setup(hass, _entry(hass))

    state = hass.states.get(ALARM)
    assert state is not None
    assert state.attributes["friendly_name"].endswith("Störung")


async def test_diagnostics_can_be_downloaded(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    controller: SimulatedEcl310,
) -> None:
    entry = _entry(hass)
    await _setup(hass, entry)

    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert result["application"] == "p330_7"
    assert "alarms" in result["groups"]
    assert HOST not in str(result)
    assert str(SERIAL_NUMBER) not in str(result)
