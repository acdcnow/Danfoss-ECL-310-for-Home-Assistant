"""Config flow for the Danfoss ECL 310 integration."""

from __future__ import annotations

from collections.abc import Iterable
import logging
from typing import Any, Final

from modbus_connection import (
    ModbusConnectionError,
    ModbusError,
    ModbusTcpParams,
    ModbusTimeoutError,
)
import voluptuous as vol

from homeassistant.components.modbus import async_get_temporary_unit
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .applications import (
    APPLICATIONS,
    Application,
    ReportedApplication,
    application_fits,
    detect_application,
    reported_application,
)
from .const import (
    CONF_APPLICATION,
    DEFAULT_APPLICATION,
    DEFAULT_PORT,
    DEFAULT_UNIT_ID,
    DOMAIN,
)
from .device import (
    APPLICATION_REFS,
    INPUT,
    SERIAL_REF,
    DanfossEcl310,
    RegisterRef,
    serial_unique_id,
)

_LOGGER = logging.getLogger(__name__)

CONF_NAME: Final = "name"

ISSUE_URL: Final = (
    "https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/issues"
)

#: The operating mode of the heating circuit proves the controller answers on
#: the given host and port.
ANSWER_REF: Final = RegisterRef(key="mode_heating", address=4200, space=INPUT)

#: The application registers identify the loaded application, so a wrong selection
#: can be caught during setup. The serial number recognises a controller whose
#: address has changed.
IDENTITY_REFS: Final[tuple[RegisterRef, ...]] = (*APPLICATION_REFS, SERIAL_REF)


async def _async_probe(
    hass: HomeAssistant, data: dict[str, Any]
) -> dict[str, int | None]:
    """Check that the controller answers on the configured address.

    The connection itself is owned by the ``modbus`` integration, so a temporary
    unit is borrowed for the duration of the flow rather than opening a socket
    here. Raises :class:`~modbus_connection.ModbusError` when it does not answer,
    and :class:`HomeAssistantError` when an existing entry already uses the same
    device over different link settings. Returns the probed values; a register
    the controller did not answer is ``None``.

    One register is read first, so an address nobody answers on is reported after
    a single timeout.
    """
    async with async_get_temporary_unit(
        hass,
        ModbusTcpParams(host=data[CONF_HOST], port=data[CONF_PORT]),
        DEFAULT_UNIT_ID,
    ) as unit:
        device = DanfossEcl310(unit)
        probed = await device.async_read_group([ANSWER_REF])
        try:
            probed |= await device.async_read_group(IDENTITY_REFS)
        except ModbusError as err:
            _LOGGER.debug("The controller does not report its identity: %s", err)
        return probed


def _application_matches(application_key: str, probed: dict[str, int | None]) -> bool:
    """Return whether the controller runs the selected application.

    Only what the controller actually reported can contradict the selection: a
    register that did not answer never blocks the setup.
    """
    return application_fits(
        APPLICATIONS[application_key], reported_application(probed)
    )


def _connection_error(err: Exception) -> str:
    """Return the key of the message that explains a failed probe."""
    if isinstance(err, ModbusTimeoutError):
        return "timeout"
    if isinstance(err, ModbusConnectionError):
        return "cannot_connect"
    if isinstance(err, ModbusError):
        return "no_ecl"
    # Home Assistant holds the device open with other link settings.
    return "device_in_use"


def _application_schema(applications: Iterable[Application]) -> vol.Schema:
    """Build the form that asks for the application."""
    return vol.Schema(
        {
            vol.Required(CONF_APPLICATION, default=DEFAULT_APPLICATION): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=application.key, label=application.name)
                        for application in applications
                    ],
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )


class DanfossEcl310ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle setting up a Danfoss ECL 310 from the UI."""

    VERSION = 1

    def __init__(self) -> None:
        """Set up the data the steps hand on to each other."""
        self._data: dict[str, Any] = {}
        self._probed: dict[str, int | None] = {}
        self._reported: ReportedApplication | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect the controller's address and verify it responds."""
        errors: dict[str, str] = {}

        if user_input is not None:
            address = {
                CONF_HOST: user_input[CONF_HOST],
                CONF_PORT: user_input[CONF_PORT],
            }
            self._async_abort_entries_match(address)

            try:
                probed = await _async_probe(self.hass, user_input)
            except (ModbusError, HomeAssistantError) as err:
                _LOGGER.debug("Probing the controller failed: %s", err)
                errors["base"] = _connection_error(err)
            except Exception:
                _LOGGER.exception("Unexpected error while probing the controller")
                errors["base"] = "unknown"
            else:
                # Two entries must not fight over one controller. If it is known
                # already, its entry takes over the address it answers on now.
                await self.async_set_unique_id(
                    serial_unique_id(probed) or user_input[CONF_HOST]
                )
                self._abort_if_unique_id_configured(updates=address)
                self._data = user_input
                self._probed = probed
                self._reported = reported_application(probed)
                if self._reported is None:
                    return await self.async_step_application()
                if detect_application(self._reported) is None:
                    return await self.async_step_unsupported()
                return await self.async_step_detected()

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                self._user_schema(), user_input
            ),
            errors=errors,
        )

    async def async_step_detected(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm the application the controller reports."""
        application = detect_application(self._reported)
        assert application is not None and self._reported is not None
        if user_input is not None:
            return self._async_create(application.key)
        return self.async_show_form(
            step_id="detected",
            data_schema=vol.Schema({}),
            description_placeholders={"application": self._reported.title},
        )

    async def async_step_application(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the application when the controller did not report one."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if _application_matches(user_input[CONF_APPLICATION], self._probed):
                return self._async_create(user_input[CONF_APPLICATION])
            errors[CONF_APPLICATION] = "application_mismatch"
        return self.async_show_form(
            step_id="application",
            data_schema=_application_schema(APPLICATIONS.values()),
            errors=errors,
        )

    async def async_step_unsupported(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Explain that the application has no profile and offer the closest one."""
        assert self._reported is not None
        if user_input is not None:
            return self._async_create(user_input[CONF_APPLICATION])
        return self.async_show_form(
            step_id="unsupported",
            data_schema=_application_schema(
                application
                for application in APPLICATIONS.values()
                if not application.strict
            ),
            description_placeholders={
                "reported": self._reported.title,
                "issue_url": ISSUE_URL,
            },
        )

    def _async_create(self, application_key: str) -> ConfigFlowResult:
        """Create the entry with the chosen application."""
        return self.async_create_entry(
            title=self._data.get(CONF_NAME) or self._default_name(),
            data={**self._data, CONF_APPLICATION: application_key},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the controller's address without recreating the entry."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                probed = await _async_probe(self.hass, user_input)
            except (ModbusError, HomeAssistantError) as err:
                _LOGGER.debug("Probing the controller failed: %s", err)
                errors["base"] = _connection_error(err)
            except Exception:
                _LOGGER.exception("Unexpected error while probing the controller")
                errors["base"] = "unknown"
            else:
                # The application is not changeable here: entities are tied to
                # the register map they were created with. Pointing the entry at
                # a controller that runs a different application is refused.
                if _application_matches(
                    entry.data.get(CONF_APPLICATION, DEFAULT_APPLICATION), probed
                ):
                    unique_id = serial_unique_id(probed) or user_input[CONF_HOST]
                    owner = self.hass.config_entries.async_entry_for_domain_unique_id(
                        DOMAIN, unique_id
                    )
                    if owner is not None and owner.entry_id != entry.entry_id:
                        return self.async_abort(reason="already_configured")
                    return self.async_update_reload_and_abort(
                        entry,
                        unique_id=unique_id,
                        data_updates=user_input,
                    )
                errors["base"] = "application_mismatch"

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str,
                    vol.Required(CONF_PORT, default=entry.data[CONF_PORT]): cv.port,
                }
            ),
            errors=errors,
        )

    def _default_name(self) -> str:
        """Suggest the next free name, e.g. ``ECL 2``."""
        return f"ECL {len(self._async_current_entries()) + 1}"

    def _user_schema(self) -> vol.Schema:
        """Build the setup form."""
        return vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): cv.port,
                vol.Optional(CONF_NAME, default=self._default_name()): str,
            }
        )
