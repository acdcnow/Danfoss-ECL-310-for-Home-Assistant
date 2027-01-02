"""The Danfoss ECL 310 integration.

Setting up an entry asks the ``modbus`` integration for a unit on the
controller's connection rather than opening a socket of our own. Two
integrations that ask for the same host and port share one connection, so their
requests serialize behind it instead of competing for the device, and Home
Assistant closes the link when the last holder unloads.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Final

from modbus_connection import ModbusError, ModbusTcpParams

from homeassistant.components.modbus import async_get_unit
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

try:  # Home Assistant 2026.12 and newer
    from homeassistant.helpers.update_coordinator import UpdateFailedUnreachable
except ImportError:  # Home Assistant 2026.11 has no unreachable variant
    UpdateFailedUnreachable = UpdateFailed

from .applications import (
    APPLICATIONS,
    Application,
    application_fits,
    reported_application,
)
from .const import (
    APPLICATION_A247_1,
    CONF_APPLICATION,
    DEFAULT_APPLICATION,
    DEFAULT_INTERVAL_ALARMS,
    DEFAULT_INTERVAL_SCHEDULE,
    DEFAULT_UNIT_ID,
    DOMAIN,
    GROUPS,
    MANUFACTURER,
    MODEL,
    schedule_registers,
)
from .device import (
    ALARM_REFS,
    APPLICATION_REFS,
    HOLDING,
    SERIAL_REF,
    DanfossEcl310,
    RegisterRef,
    build_register_refs,
    serial_unique_id,
)
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

#: The integration is set up in the UI only.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS: Final[list[Platform]] = [
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
]

#: Number unique-id suffixes removed from A247.1 in 1.5.1. Their parameters
#: belong to other applications (A347.x and A247.3/A347.2), so a controller
#: running A247.1 never answered them.
_OBSOLETE_A247_NUMBER_SUFFIXES: Final[frozenset[str]] = frozenset(
    {
        "number_11608",
        "number_11609",
        "number_12067",
    }
)


def _writable_refs(application: Application, group: str) -> list[RegisterRef]:
    """Holding-register references for the writable entities of one group.

    Every number and switch is read back from its own register so the slider or
    the toggle follows what the controller actually holds. The setpoints that are
    tuned while watching the flow temperature are polled with the status group;
    the rest changes rarely and is polled with the settings group, which keeps
    the fast cycle short. They are decoded as signed values because several are
    relative temperatures that go below zero, and an unsigned read would show
    those as values above 65000.
    """
    return [
        RegisterRef(
            key=config["key"],
            address=config["address"],
            space=HOLDING,
            signed=True,
        )
        for config in [*application.numbers, *application.switches]
        if config.get("coordinator", "status") == group
    ]


def get_application(entry: ConfigEntry) -> Application:
    """Return the application profile an entry was set up for.

    Entries created before the application became selectable carry no
    ``application`` value and are, by definition, A247.1.
    """
    return APPLICATIONS[entry.data.get(CONF_APPLICATION, DEFAULT_APPLICATION)]


def _async_remove_obsolete_entities(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Remove registry entries for parameters absent from A247.1."""
    registry = er.async_get(hass)
    obsolete = {
        f"{entry.entry_id}_{suffix}" for suffix in _OBSOLETE_A247_NUMBER_SUFFIXES
    }
    for entity_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity_entry.unique_id in obsolete:
            registry.async_remove(entity_entry.entity_id)


async def _async_identify_by_serial(
    hass: HomeAssistant, entry: ConfigEntry, device: DanfossEcl310
) -> None:
    """Replace the address as the unique id of an entry with the serial number.

    Entities and devices are tied to the entry id, so they are not affected. The
    entry keeps the address as its id if the controller does not report a serial
    number or if another entry already uses it.
    """
    if entry.unique_id != entry.data[CONF_HOST]:
        return
    try:
        unique_id = serial_unique_id(await device.async_read_group([SERIAL_REF]))
    except ModbusError:
        return
    if unique_id is None or hass.config_entries.async_entry_for_domain_unique_id(
        DOMAIN, unique_id
    ):
        return
    hass.config_entries.async_update_entry(entry, unique_id=unique_id)


def _application_issue_id(entry: ConfigEntry) -> str:
    """Return the id of the repair issue about the application of an entry."""
    return f"application_mismatch_{entry.entry_id}"


async def _async_check_application(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device: DanfossEcl310,
    application: Application,
) -> None:
    """Raise a repair issue if the controller runs another application.

    That happens when another application key is loaded later. The entry stays as
    it is, because its entities belong to the application it was set up for.
    """
    try:
        reported = reported_application(await device.async_read_group(APPLICATION_REFS))
    except ModbusError:
        return
    if reported is None or application_fits(application, reported):
        ir.async_delete_issue(hass, DOMAIN, _application_issue_id(entry))
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        _application_issue_id(entry),
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="application_mismatch",
        translation_placeholders={
            "name": entry.title,
            "selected": application.name,
            "reported": reported.title,
        },
    )


def _schedule_refs(application: Application) -> list[RegisterRef]:
    """Register references for the weekly program of each circuit.

    These live in a controller-wide block that Danfoss does not list as
    application parameters, so a controller that does not answer them leaves the
    schedule entities unavailable instead of failing the whole entry.
    """
    return [
        RegisterRef(key=key, address=address, space=HOLDING)
        for _label, circuit in application.schedules
        for key, address in schedule_registers(circuit)
    ]


class DanfossCoordinator(DataUpdateCoordinator[dict[str, int | None]]):
    """Poll one group of registers from the controller."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        device: DanfossEcl310,
        refs: list[RegisterRef],
        name: str,
        interval: int,
    ) -> None:
        """Set up the coordinator for a single register group."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{entry.title} {name}",
            update_interval=timedelta(seconds=interval),
        )
        self.device = device
        #: The registers this group reads.
        self.refs = tuple(refs)

    async def _async_update_data(self) -> dict[str, int | None]:
        """Read every register in this group.

        A ``ModbusError`` here means the link is down or the controller did not
        answer at all; raising :class:`UpdateFailedUnreachable` (or
        :class:`UpdateFailed` before 2026.12) marks the entities unavailable
        until the next successful poll and logs the failure at info level, so a
        controller that is simply switched off does not fill the log. Reconnecting
        is automatic, so the entry must not be reloaded.
        """
        try:
            return await self.device.async_read_group(self.refs)
        except ModbusError as err:
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN,
                translation_key="modbus_error",
            ) from err


@dataclass
class DanfossRuntimeData:
    """Objects the entity platforms read from."""

    device: DanfossEcl310
    #: The register map this entry was set up with.
    application: Application
    #: Device information per entity group. Every entry is a child device of the
    #: controller, which the entity platform creates on its own.
    device_info: Mapping[str, dr.ChildDeviceInfo]
    status: DanfossCoordinator
    temperature: DanfossCoordinator
    settings: DanfossCoordinator
    #: The alarms the controller reports.
    alarms: DanfossCoordinator
    #: The weekly program, polled slowly. ``None`` for an application that does
    #: not expose one.
    schedule: DanfossCoordinator | None = None

    def coordinator(self, name: str) -> DanfossCoordinator:
        """Return a coordinator by the name used in ``INTERVAL_ENTITIES``."""
        return getattr(self, name)


#: This integration's config entry, carrying its runtime data.
DanfossConfigEntry = ConfigEntry[DanfossRuntimeData]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services of the integration."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: DanfossConfigEntry) -> None:
    """Set up a Danfoss ECL 310 from a config entry."""
    unit = async_get_unit(
        hass,
        entry,
        ModbusTcpParams(host=entry.data[CONF_HOST], port=entry.data[CONF_PORT]),
        DEFAULT_UNIT_ID,
    )
    device = DanfossEcl310(unit)
    application = get_application(entry)
    if application.key == APPLICATION_A247_1:
        _async_remove_obsolete_entities(hass, entry)

    coordinators: dict[str, DanfossCoordinator] = {}
    for name, configs, interval in application.sensor_groups:
        refs = build_register_refs(configs)
        refs.extend(_writable_refs(application, name))
        coordinator = DanfossCoordinator(hass, entry, device, refs, name, interval)
        # Raises ConfigEntryNotReady if the controller cannot be reached, so
        # Home Assistant retries setup instead of creating dead entities.
        await coordinator.async_config_entry_first_refresh()
        coordinators[name] = coordinator

    await _async_identify_by_serial(hass, entry, device)
    await _async_check_application(hass, entry, device, application)

    settings = coordinators["settings"]

    # A group of its own with a plain refresh, so a controller that does not
    # answer the alarm registers leaves only the alarm indicator unavailable.
    alarms = DanfossCoordinator(
        hass, entry, device, list(ALARM_REFS), "alarms", DEFAULT_INTERVAL_ALARMS
    )
    await alarms.async_refresh()

    schedule: DanfossCoordinator | None = None
    if application.schedules:
        # A plain refresh rather than ``async_config_entry_first_refresh``: the
        # weekly program sits in a block Danfoss does not document as an
        # application parameter, so a controller that does not answer it must
        # cost the schedule entities and nothing else.
        schedule = DanfossCoordinator(
            hass,
            entry,
            device,
            _schedule_refs(application),
            "schedule",
            DEFAULT_INTERVAL_SCHEDULE,
        )
        await schedule.async_refresh()

    # The controller itself carries the identity and nothing else; it is the
    # parent of the group devices, which hold all the entities. ``DeviceInfo``
    # is a dataclass since Home Assistant 2026.11, so it is handed over whole
    # instead of being unpacked into keyword arguments.
    controller = dr.async_get(hass).async_get_or_create_from_info(
        config_entry_id=entry.entry_id,
        device_info=_controller_device_info(entry, settings.data),
    )

    entry.runtime_data = DanfossRuntimeData(
        device=device,
        application=application,
        device_info=_group_device_info(entry, controller.id),
        status=coordinators["status"],
        temperature=coordinators["temperature"],
        settings=settings,
        alarms=alarms,
        schedule=schedule,
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: DanfossConfigEntry) -> None:
    """Unload a config entry.

    There is nothing to tear down here: the connection belongs to the ``modbus``
    integration, which closes it once the last entry holding a unit on it
    unloads. A platform that cannot be unloaded raises a translated
    ``ConfigEntryError`` instead of the caller having to check a ``False``.
    """
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the repair issue of an entry together with the entry."""
    ir.async_delete_issue(hass, DOMAIN, _application_issue_id(entry))


def _controller_device_info(
    entry: ConfigEntry, data: Mapping[str, int | None]
) -> dr.DeviceInfo:
    """Describe the controller to the device registry.

    The identity registers are taken from the settings coordinator, which has
    already read them, rather than from a sensor entity. Reading them from
    sensors that were disabled by default is why they never reached the registry
    before.
    """
    serial_number = data.get("system_serial_number")
    firmware = data.get("system_firmware")
    hardware = data.get("system_hardware")

    device_info = dr.DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer=MANUFACTURER,
        model=MODEL,
        configuration_url=f"http://{entry.data[CONF_HOST]}",
    )
    # Since Home Assistant 2026.11 a field left unset stays ``UNDEFINED``, while
    # ``None`` is a value like any other and would be written to the registry. A
    # register the controller did not answer is therefore omitted, not cleared.
    if serial_number is not None:
        device_info.serial_number = str(serial_number)
    if firmware is not None:
        device_info.sw_version = f"{firmware >> 8}.{firmware & 0xFF:02d}"
    if hardware is not None:
        device_info.hw_version = f"Rev {hardware}"
    return device_info


def _group_device_info(
    entry: ConfigEntry, controller_device_id: str
) -> dict[str, dr.ChildDeviceInfo]:
    """Build one child device per entity group.

    A child device carries no identity of its own - no manufacturer, model,
    serial number or configuration URL, only a name and a link to its parent -
    which is exactly what the device registry expects of one. The entities
    reference these through ``_attr_device_info`` and the entity platform creates
    the devices from them.
    """
    return {
        group: dr.ChildDeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{group}")},
            parent_device_id=controller_device_id,
            translation_key=group,
        )
        for group in GROUPS
    }