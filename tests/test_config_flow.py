"""Setting up and changing an entry, with a simulated controller."""

from __future__ import annotations

from typing import Any

from modbus_connection import (
    IllegalDataAddressError,
    ModbusConnectionError,
    ModbusError,
    ModbusTimeoutError,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from simulator import SERIAL_NUMBER, SimulatedEcl310, SimulatedNetwork

DOMAIN = "danfoss_ecl310"
HOST = "192.0.2.10"
OTHER_HOST = "192.0.2.20"
ADDRESS = {"host": HOST, "port": 502}


async def _submit_address(hass: HomeAssistant, host: str = HOST) -> dict[str, Any]:
    """Open the setup form and enter an address."""
    form = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert form["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        form["flow_id"], {"host": host, "port": 502, "name": "Haus"}
    )


async def _submit(
    hass: HomeAssistant, form: dict[str, Any], data: dict[str, Any]
) -> dict[str, Any]:
    result = await hass.config_entries.flow.async_configure(form["flow_id"], data)
    await hass.async_block_till_done()
    return result


def _existing_entry(
    hass: HomeAssistant, host: str = HOST, serial_number: int = SERIAL_NUMBER
) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Haus",
        data={"host": host, "port": 502, "application": "p330_7"},
        unique_id=str(serial_number),
    )
    entry.add_to_hass(hass)
    return entry


async def test_the_application_is_detected(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    form = await _submit_address(hass)
    assert form["step_id"] == "detected"
    assert form["description_placeholders"] == {"application": "P330.7 V03"}

    result = await _submit(hass, form, {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Haus"
    assert result["data"] == {**ADDRESS, "name": "Haus", "application": "p330_7"}
    assert result["result"].unique_id == str(SERIAL_NUMBER)
    assert controller.writes == []


async def test_the_application_is_asked_for_if_it_is_not_reported(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    controller.refused = {2059, 2060, 2061, 2062}

    form = await _submit_address(hass)
    assert form["step_id"] == "application"
    result = await _submit(hass, form, {"application": "a230_1"})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["application"] == "a230_1"


async def test_an_unsupported_application_is_named(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    controller.set_application("A", 266, 1, 3)

    form = await _submit_address(hass)
    assert form["step_id"] == "unsupported"
    assert form["description_placeholders"]["reported"] == "A266.1 V03"
    result = await _submit(hass, form, {"application": "a247_1"})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["application"] == "a247_1"


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (ModbusConnectionError(), "cannot_connect"),
        (ModbusTimeoutError(), "timeout"),
        (IllegalDataAddressError(), "no_ecl"),
    ],
)
async def test_a_failed_connection_is_explained(
    hass: HomeAssistant, controller: SimulatedEcl310, error: ModbusError, message: str
) -> None:
    controller.error = error

    form = await _submit_address(hass)

    assert form["step_id"] == "user"
    assert form["errors"] == {"base": message}
    # One request only, so a dead address costs a single timeout.
    assert len(controller.reads) == 1
    assert controller.open_connections == 0

    controller.error = None
    form = await _submit(hass, form, {**ADDRESS, "name": "Haus"})
    assert form["step_id"] == "detected"


async def test_the_same_address_is_not_set_up_twice(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    _existing_entry(hass)

    result = await _submit_address(hass)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_a_known_controller_updates_its_address(
    hass: HomeAssistant, controller: SimulatedEcl310
) -> None:
    entry = _existing_entry(hass, host=OTHER_HOST)

    result = await _submit_address(hass)
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data["host"] == HOST


async def test_the_address_can_be_changed(
    hass: HomeAssistant, network: SimulatedNetwork, controller: SimulatedEcl310
) -> None:
    network.controllers[OTHER_HOST] = controller
    entry = _existing_entry(hass)

    form = await entry.start_reconfigure_flow(hass)
    result = await _submit(hass, form, {**ADDRESS, "host": OTHER_HOST})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {"host": OTHER_HOST, "port": 502, "application": "p330_7"}


async def test_the_address_of_another_application_is_refused(
    hass: HomeAssistant, network: SimulatedNetwork
) -> None:
    network.controllers[OTHER_HOST] = SimulatedEcl310("a247_1")
    entry = _existing_entry(hass)

    form = await entry.start_reconfigure_flow(hass)
    form = await _submit(hass, form, {**ADDRESS, "host": OTHER_HOST})

    assert form["type"] is FlowResultType.FORM
    assert form["errors"] == {"base": "application_mismatch"}
    assert entry.data["host"] == HOST


async def test_the_address_of_another_entry_is_refused(
    hass: HomeAssistant, network: SimulatedNetwork
) -> None:
    other = network.controllers[OTHER_HOST] = SimulatedEcl310()
    other.set_serial_number(99)
    _existing_entry(hass, host=OTHER_HOST, serial_number=99)
    entry = _existing_entry(hass)

    form = await entry.start_reconfigure_flow(hass)
    result = await _submit(hass, form, {**ADDRESS, "host": OTHER_HOST})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data["host"] == HOST
