"""Constants for the Danfoss ECL 310 integration.

Every entity this integration exposes is described declaratively here, so
adding a register does not mean touching the entity code.

Sensor configuration keys
-------------------------
``key``
    Unique per config entry. Also the key the coordinator stores the value
    under, and the suffix of the entity's unique id.
``name``
    English name. The prefix (``Mode:``, ``Temp:``, ``Limit:``, ...) groups
    the entities alphabetically. The displayed name comes from the translation
    files under the key ``entity.translation_key_for`` derives from this text,
    and the entity id is built from it, so changing it changes both.
``addr``
    Modbus register address, as documented by Danfoss (not the 4xxxx/3xxxx
    reference notation).
``type``
    ``"input"`` for input registers (FC04), ``"holding"`` for holding
    registers (FC03).
``signed``
    ``True`` to decode the register as a two's-complement int16. Temperatures
    may be negative; counters, serial numbers and status codes may not.
    Defaults to ``False``.
``scale``
    Multiplier applied to the raw register (``0.01`` turns ``2350`` into
    ``23.50``). Defaults to ``1``.
``unit`` / ``device_class`` / ``icon`` / ``precision``
    Passed straight to the entity.
``entity_category``
    ``EntityCategory.DIAGNOSTIC`` or ``EntityCategory.CONFIG``.
``trans_key``
    Marks a 0/1/2 status code and names the set of texts it is shown with. The
    value is exposed as ``str(int)`` so it matches the numbered ``state``
    translations of the entity, which sit next to its name.
``enabled_default``
    ``False`` to register the entity as disabled. Defaults to ``True``.
``value_fn``
    Optional callable applied to the raw value, overriding ``scale``.
    Used for values that are not a plain scalar, such as the packed
    firmware revision.
``count``
    Number of consecutive registers the value spans. ``2`` reads a 32-bit
    value, high word first. Defaults to ``1``.
``state_class``
    Passed straight to the entity (``measurement`` or ``total_increasing``).
``device_group``
    Names the child device explicitly, overriding the default grouping.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.util import slugify

DOMAIN: Final = "danfoss_ecl310"

MANUFACTURER: Final = "Danfoss"
MODEL: Final = "ECL 310"

DEFAULT_PORT: Final = 502

#: The ECL 310 answers on a fixed Modbus station address. Danfoss documents
#: 254 for application 247.1 (V01), and it is not user configurable, so it is
#: a constant here rather than a config flow option.
DEFAULT_UNIT_ID: Final = 254

#: Config entry key holding the selected ECL application. Entries created before
#: the application became selectable do not have it and are treated as
#: :data:`DEFAULT_APPLICATION`, so nothing changes for existing installs.
CONF_APPLICATION: Final = "application"

APPLICATION_A247_1: Final = "a247_1"
APPLICATION_P330_7: Final = "p330_7"
APPLICATION_A230_1: Final = "a230_1"
DEFAULT_APPLICATION: Final = APPLICATION_A247_1

#: Holding registers that identify the application loaded on the controller. For
#: P330.7 V03 they hold ``80`` (the letter P in ASCII), ``330``, ``7`` and
#: ``0x0300`` (the version is the high byte).
APP_PREFIX_REGISTER: Final = 2059
APP_KEY_REGISTER: Final = 2060
APP_SUBTYPE_REGISTER: Final = 2061
APP_VERSION_REGISTER: Final = 2062

#: Registers that sum up the alarms, one bit per alarm (parameters 1024 and 1025 of
#: the Danfoss communication description). The higher alarm numbers come first.
ALARMS_17_32_REGISTER: Final = 1023
ALARMS_1_16_REGISTER: Final = 1024

#: English name of the alarm indicator.
ALARM_NAME: Final = "Alarm"

# Polling intervals, in seconds.
DEFAULT_INTERVAL_STATUS: Final = 30
DEFAULT_INTERVAL_TEMPERATURE: Final = 60
DEFAULT_INTERVAL_SETTINGS: Final = 600
DEFAULT_INTERVAL_ALARMS: Final = 60

#: Ceiling for a single block read, below the protocol limit of 125 registers.
MAX_BLOCK_LENGTH: Final = 100

#: Raw value an unconnected temperature input reports. The controller's own
#: display shows ``--`` for the 192.00 °C marker.
NO_SENSOR_RAW: Final = 19200


def decode_sensor_value(config: Mapping[str, Any], raw: int | None) -> Any:
    """Decode one raw register for a sensor.

    Unconnected temperature inputs report 192.00 °C. That is the controller's
    "no sensor" marker, not a reading, so it becomes ``None`` (unknown in Home
    Assistant) just like the ``--`` on the controller's display.
    """
    if raw is None:
        return None
    if (
        config.get("device_class") == SensorDeviceClass.TEMPERATURE
        and raw == NO_SENSOR_RAW
    ):
        return None
    if (value_fn := config.get("value_fn")) is not None:
        return value_fn(raw)
    scale = config.get("scale", 1)
    value: int | float = raw * scale if scale != 1 else raw
    if config.get("trans_key") is not None:
        # The state translations are keyed by the plain status code
        # ("0", "1", ...), so an integral float must not become "0.0".
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value)
    return value


# --- Entity grouping ------------------------------------------------------------
# The entities are spread over several devices: one for the controller itself and
# a child device per group. Home Assistant child devices are exactly this - a
# lightweight logical part of a parent device - so the groups nest under the
# controller in the interface rather than showing up as unrelated devices.
GROUP_CONTROLS: Final = "controls"
GROUP_SENSORS: Final = "sensors"
GROUP_PUMPS: Final = "pumps"
GROUP_METERS: Final = "meters"
#: Applications with several circuits (P330.7) put each circuit's entities on a
#: device of its own. A device only exists once an entity uses it, so these are
#: not created for A247.1.
GROUP_MASTER: Final = "master"
GROUP_CIRCUIT_1: Final = "circuit_1"
GROUP_CIRCUIT_2: Final = "circuit_2"
#: The domestic hot water circuit of the single-circuit applications. Its
#: settings are kept apart from the heating circuit's, so the two sets of
#: sliders do not share one page.
GROUP_DHW: Final = "dhw"
#: Weekly programs and polling intervals used to share the Configuration
#: device. They now have topic devices of their own; the entities keep their
#: names, unique ids and ``configuration_`` entity ids.
GROUP_SCHEDULE_HEATING: Final = "schedule_heating"
GROUP_SCHEDULE_DHW: Final = "schedule_dhw"
GROUP_SCHEDULE_CIRCULATION: Final = "schedule_circulation"
GROUP_SCHEDULE_RELAY_P2: Final = "schedule_relay_p2"
GROUP_POLLING: Final = "polling"
GROUP_CONFIGURATION: Final = "configuration"
GROUP_DIAGNOSTICS: Final = "diagnostics"

#: English names of the child devices, in the order they are created. The
#: displayed name is translated (``device.<group>.name``); this one is part of the
#: entity ids.
GROUP_NAMES: Final[dict[str, str]] = {
    GROUP_CONTROLS: "Controls",
    GROUP_SENSORS: "Sensors",
    GROUP_PUMPS: "Pumps",
    GROUP_METERS: "Meters",
    GROUP_MASTER: "Master Circuit",
    GROUP_CIRCUIT_1: "Heating Circuit 1",
    GROUP_CIRCUIT_2: "Heating Circuit 2",
    GROUP_DHW: "DHW Circuit",
    GROUP_SCHEDULE_HEATING: "Heating Schedule",
    GROUP_SCHEDULE_DHW: "DHW Schedule",
    GROUP_SCHEDULE_CIRCULATION: "Circulation Pump P3 Schedule",
    GROUP_SCHEDULE_RELAY_P2: "Relay P2 Schedule",
    GROUP_POLLING: "Polling Intervals",
    GROUP_CONFIGURATION: "Configuration",
    GROUP_DIAGNOSTICS: "Diagnostics",
}

GROUPS: Final[tuple[str, ...]] = tuple(GROUP_NAMES)

#: The pumps are read alongside the rest of the status registers but get a device
#: of their own, so they are called out by key.
PUMP_KEYS: Final[frozenset[str]] = frozenset(
    {
        "pump_1",
        "pump_2",
        "pump_3",
        "manual_pump_1",
        "manual_pump_2",
        "manual_pump_3",
    }
)


def device_group_for_sensor(config: Mapping[str, Any]) -> str:
    """Return which device a read-only entity belongs on.

    Pumps have a device of their own. Diagnostic entities - the limits, the
    setpoint read-backs and the system information - are kept together so they
    can be tucked away. Everything else is a live reading and goes with the
    sensors. An entry can name its device explicitly with ``device_group``.
    """
    if (group := config.get("device_group")) is not None:
        return group
    if config["key"] in PUMP_KEYS:
        return GROUP_PUMPS
    if config.get("entity_category") is EntityCategory.DIAGNOSTIC:
        return GROUP_DIAGNOSTICS
    return GROUP_SENSORS


# --- Status and operating modes -------------------------------------------------
SENSORS_STATUS: Final[list[dict[str, Any]]] = [
    {"key": "mode_heating", "name": "Mode: Heating", "addr": 4200, "type": "input", "trans_key": "operating_mode", "icon": "mdi:radiator"},
    {"key": "mode_dhw", "name": "Mode: DHW", "addr": 4201, "type": "input", "trans_key": "operating_mode", "icon": "mdi:water-boiler"},

    {"key": "pump_1", "name": "Mode: Pump P1", "addr": 4005, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:pump"},
    {"key": "pump_2", "name": "Mode: Pump P2", "addr": 4006, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:pump"},
    {"key": "pump_3", "name": "Mode: Pump P3", "addr": 4007, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:pump"},

    {"key": "valve_m1_opening", "name": "Mode: Valve M1 Opening", "addr": 3999, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:valve-open"},
    {"key": "valve_m1_closing", "name": "Mode: Valve M1 Closing", "addr": 4000, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:valve-closed"},
    {"key": "valve_m2_opening", "name": "Mode: Valve M2 Opening", "addr": 4001, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:valve-open"},
    {"key": "valve_m2_closing", "name": "Mode: Valve M2 Closing", "addr": 4002, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:valve-closed"},
    {"key": "valve_m3_opening", "name": "Mode: Valve M3 Opening", "addr": 4003, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:valve-open"},
    {"key": "valve_m3_closing", "name": "Mode: Valve M3 Closing", "addr": 4004, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:valve-closed"},

    {"key": "manual_valve_m1", "name": "Mode: Manual Valve M1", "addr": 4059, "type": "input", "trans_key": "valve_manual_mode", "icon": "mdi:cog"},
    {"key": "manual_valve_m2", "name": "Mode: Manual Valve M2", "addr": 4060, "type": "input", "trans_key": "valve_manual_mode", "icon": "mdi:cog"},
    {"key": "manual_valve_m3", "name": "Mode: Manual Valve M3", "addr": 4061, "type": "input", "trans_key": "valve_manual_mode", "icon": "mdi:cog"},

    {"key": "manual_pump_1", "name": "Mode: Manual Pump P1", "addr": 4065, "type": "input", "trans_key": "pump_mode", "icon": "mdi:cog"},
    {"key": "manual_pump_2", "name": "Mode: Manual Pump P2", "addr": 4066, "type": "input", "trans_key": "pump_mode", "icon": "mdi:cog"},
    {"key": "manual_pump_3", "name": "Mode: Manual Pump P3", "addr": 4067, "type": "input", "trans_key": "pump_mode", "icon": "mdi:cog"},

    # Where each circuit sits inside its weekly program, which is not the same
    # as its operating mode: the mode says how the circuit is run, the state
    # says whether the comfort or the setback period is running right now.
    # 0 setback, 1 pre-comfort, 2 comfort, 3 pre-setback.
    {"key": "circuit_1_state", "name": "Mode: Heating State", "addr": 4210, "type": "input", "trans_key": "circuit_state", "icon": "mdi:calendar-clock"},
    {"key": "circuit_2_state", "name": "Mode: DHW State", "addr": 4211, "type": "input", "trans_key": "circuit_state", "icon": "mdi:calendar-clock"},
]


# --- Temperatures and limits ----------------------------------------------------
# Temperatures are signed: outdoor and flow readings go below zero.
# The sensor labels follow the A247 application diagram: S2 is the DHW return,
# S4 the DHW flow, S5 the heating return and S6 the upper DHW storage. The keys
# keep their original names - they are part of the unique ids of existing
# installs, and an existing entity keeps the entity id it was created with.
SENSORS_TEMPERATURE: Final[list[dict[str, Any]]] = [
    {"key": "temp_s1_outdoor", "name": "Temp: Outdoor (S1)", "addr": 10200, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "precision": 1},
    {"key": "temp_s2_room", "name": "Temp: DHW Return (S2)", "addr": 10201, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "precision": 1},
    {"key": "temp_s3_flow", "name": "Temp: Flow (S3)", "addr": 10202, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "precision": 1},
    {"key": "temp_s4_dhw", "name": "Temp: DHW Flow (S4)", "addr": 10203, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "precision": 1},
    {"key": "temp_s5", "name": "Temp: Heating Return (S5)", "addr": 10204, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "precision": 1},
    {"key": "temp_s6", "name": "Temp: DHW Storage Upper (S6)", "addr": 10205, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "precision": 1},

    {"key": "flow_target_calc", "name": "Temp: Flow Target (Calc)", "addr": 11252, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "icon": "mdi:thermostat-auto", "precision": 2},
    # The return temperature limit the controller is applying right now (ECL
    # parameter 11255). It follows the return limit curve, so it belongs with the
    # live readings rather than with the settings. The controller reports it in
    # hundredths of a degree, like the flow target and the sensor readings.
    {"key": "temp_return_limit_active", "name": "Temp: Return Limit (Active)", "addr": 11254, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "precision": 1, "icon": "mdi:thermometer-chevron-down"},

    # Room temperature influence on the flow temperature (parameters 11182 and
    # 11183). The keys keep their original names because they are part of the
    # unique ids of existing installs, but the earlier "Return (Day/Night)"
    # label was wrong: both the controller's own menu and the reference lists
    # describe these two registers as the max./min. room influence, which is a
    # percentage, not a temperature.
    {"key": "return_limit_day", "name": "Limit: Room Influence Max", "addr": 11181, "type": "input", "signed": True, "scale": 0.1, "icon": "mdi:home-thermometer-outline", "precision": 1},
    {"key": "return_limit_night", "name": "Limit: Room Influence Min", "addr": 11182, "type": "input", "signed": True, "scale": 0.1, "icon": "mdi:home-thermometer-outline", "precision": 1},
    # Summer cut-out (Danfoss's "Sommer-Aus / Summer, cut-out"). Its parameter
    # ID is 11179, and the controller serves an ECL parameter *n* at the
    # zero-based register *n - 1*, so the cut-out is at 11178. The limit is a
    # whole-degree value (0...50 °C, 0 = OFF), unlike the tenth-degree room
    # setpoints next to it, so it is not scaled by 0.1. Register 11180 is the
    # setback setpoint (parameter 11181), not the cut-out - reading it here
    # showed a 19.0 °C setback as 190.
    {"key": "summer_cutout", "name": "Limit: Summer Cutout", "addr": 11178, "type": "input", "scale": 1, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "icon": "mdi:weather-sunny-off"},

    # Further application-247.1 readings. The controller reports these in
    # hundredths of a degree, so they are scaled by 0.01.
    {"key": "temp_outdoor_acc", "name": "Temp: Outdoor (Acc.)", "addr": 11099, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "icon": "mdi:thermometer", "precision": 2},
    {"key": "temp_reference", "name": "Temp: Reference Place", "addr": 11500, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "icon": "mdi:map-marker", "precision": 2},
    # Room temperature as measured by a remote control unit (ECA 30/31) on
    # address A. Disabled by default: without such a unit the register reads
    # the 192.00 °C "no sensor" marker that every unconnected input reports.
    {"key": "temp_eca_a", "name": "Temp: Room (ECA A)", "addr": 10212, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "icon": "mdi:remote", "precision": 1, "enabled_default": False},
]


# --- Settings, limits and system information ------------------------------------
SENSORS_SETTINGS: Final[list[dict[str, Any]]] = [
    {"key": "limit_outdoor_min", "name": "Limit: Min Outdoor", "addr": 10499, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    {"key": "limit_outdoor_max", "name": "Limit: Max Outdoor", "addr": 10504, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    # Frost protection of the DHW circuit (parameter 12093, register 12092). The
    # heating circuit has its own one at register 11092, further down. The name
    # keeps its original text because the A247.1 dashboard refers to the entity
    # id it generates.
    {"key": "limit_frost", "name": "Limit: Frost Protection", "addr": 12092, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "limit_flow_min", "name": "Limit: Flow Min", "addr": 11176, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "limit_flow_max", "name": "Limit: Flow Max", "addr": 11177, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},

    # Read-back of the setpoints the number entities write. These are the room
    # temperature setpoints of the heating circuit, not flow temperatures.
    {"key": "target_flow_status", "name": "Set: Comfort Target (Read)", "addr": 11179, "type": "input", "signed": True, "scale": 0.1, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    {"key": "target_setback_status", "name": "Set: Setback Target (Read)", "addr": 11180, "type": "input", "signed": True, "scale": 0.1, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    {"key": "target_dhw", "name": "Set: DHW Normal (Read)", "addr": 12189, "type": "input", "signed": True, "scale": 0.1, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    {"key": "target_dhw_setback", "name": "Set: DHW Setback (Read)", "addr": 12190, "type": "input", "signed": True, "scale": 0.1, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},

    # Read-back of the pump protection and start temperatures the number
    # entities write. Whole degrees, so no ``scale``.
    {"key": "pump_frost_status", "name": "Set: Pump Frost Protection (Read)", "addr": 11076, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "pump_start_status", "name": "Set: Pump Start Temperature (Read)", "addr": 11077, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "pump_circ_frost_status", "name": "Set: Circ Pump Frost Protection (Read)", "addr": 12075, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},

    # Demand offset of the DHW circuit, Danfoss's "Bedarfserhöhung" (parameter
    # 12017, so register 12016). It raises the flow temperature the DHW circuit
    # asks for, which gives the mixing valve more margin when the flow stays
    # below the calculated target. Read back next to the number entity that
    # writes it: the guide documents the range as OFF / 1 to 20 K, so a value
    # ten times the controller's display would mean the register counts tenths
    # after all.
    {"key": "demand_offset_status", "name": "Set: Demand Offset (DHW, Read)", "addr": 12016, "type": "input", "unit": UnitOfTemperature.KELVIN, "entity_category": EntityCategory.DIAGNOSTIC},

    # Return temperature limit of the heating circuit. The controller lowers the
    # flow temperature when the return comes back too warm, which keeps a boiler
    # in its condensing range and protects a district heating substation. The
    # curve is given as two corners (X = outdoor, Y = return temperature), and
    # the two influence values scale how hard the limit acts.
    {"key": "limit_return_temp", "name": "Limit: Return Temperature", "addr": 11027, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "limit_return_x1", "name": "Limit: Return Curve X1 (Outdoor)", "addr": 11030, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "limit_return_y1", "name": "Limit: Return Curve Y1 (Return)", "addr": 11031, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "limit_return_x2", "name": "Limit: Return Curve X2 (Outdoor)", "addr": 11032, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "limit_return_y2", "name": "Limit: Return Curve Y2 (Return)", "addr": 11033, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "limit_return_influence_max", "name": "Limit: Return Influence Max", "addr": 11034, "type": "input", "signed": True, "scale": 0.1, "icon": "mdi:arrow-left-bold-outline", "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    {"key": "limit_return_influence_min", "name": "Limit: Return Influence Min", "addr": 11035, "type": "input", "signed": True, "scale": 0.1, "icon": "mdi:arrow-left-bold-outline", "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    {"key": "limit_return_adaptation", "name": "Set: Return Adaptation Time", "addr": 11036, "type": "input", "unit": "s", "icon": "mdi:timer-sand", "entity_category": EntityCategory.DIAGNOSTIC},

    # Heating schedule helpers. "Auto saving" shortens the comfort period when
    # the building is already warm enough; the controller stores OFF as -30.
    # "Heat up boost" adds a percentage to the flow temperature while the
    # circuit recovers from setback, 0 meaning off.
    {"key": "auto_saving", "name": "Set: Auto Saving", "addr": 11010, "type": "input", "signed": True, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE, "icon": "mdi:clock-fast", "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "heat_up_boost", "name": "Set: Heat Up Boost", "addr": 11011, "type": "input", "unit": "%", "icon": "mdi:rocket-launch-outline", "entity_category": EntityCategory.DIAGNOSTIC},
    # Whether DHW charging closes the heating circuit. The raw value is 0 or 1,
    # so it shares the on/off translation of the other switches.
    {"key": "dhw_priority", "name": "Mode: DHW Priority", "addr": 11051, "type": "input", "trans_key": "simple_on_off", "icon": "mdi:water-boiler", "entity_category": EntityCategory.DIAGNOSTIC},

    # Control loop of the motorised valve, the values that decide how fast and
    # how far it moves. Useful when a circuit oscillates around its setpoint.
    {"key": "valve_xp", "name": "Set: Valve Xp", "addr": 11183, "type": "input", "unit": "K", "icon": "mdi:tune-variant", "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "valve_tn", "name": "Set: Valve Tn", "addr": 11184, "type": "input", "unit": "s", "icon": "mdi:tune-variant", "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "valve_runtime", "name": "Set: Valve Runtime", "addr": 11185, "type": "input", "unit": "s", "icon": "mdi:timer-sand", "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "valve_nz", "name": "Set: Valve Neutral Zone", "addr": 11186, "type": "input", "unit": "K", "icon": "mdi:tune-variant", "entity_category": EntityCategory.DIAGNOSTIC},

    # Return temperature limit and valve control loop of the DHW circuit. The
    # DHW return limit temperature itself is a number entity, so it is not
    # repeated here.
    {"key": "limit_return_influence_max_dhw", "name": "Limit: Return Influence Max (DHW)", "addr": 12034, "type": "input", "signed": True, "scale": 0.1, "icon": "mdi:arrow-left-bold-outline", "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    {"key": "limit_return_influence_min_dhw", "name": "Limit: Return Influence Min (DHW)", "addr": 12035, "type": "input", "signed": True, "scale": 0.1, "icon": "mdi:arrow-left-bold-outline", "entity_category": EntityCategory.DIAGNOSTIC, "precision": 1},
    {"key": "limit_return_adaptation_dhw", "name": "Set: Return Adaptation Time (DHW)", "addr": 12036, "type": "input", "unit": "s", "icon": "mdi:timer-sand", "entity_category": EntityCategory.DIAGNOSTIC},

    # System information. Unsigned: these are identity values, not temperatures,
    # so a serial number above 32767 must not be decoded as negative.
    {"key": "system_serial_number", "name": "System: Serial Number", "addr": 36, "type": "holding", "icon": "mdi:barcode", "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "system_app_key", "name": "System: Application Key", "addr": 2060, "type": "holding", "icon": "mdi:key-variant", "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "system_firmware", "name": "System: Firmware", "addr": 34, "type": "holding", "icon": "mdi:chip", "entity_category": EntityCategory.DIAGNOSTIC, "value_fn": lambda raw: f"{raw >> 8}.{raw & 0xFF:02d}"},
    {"key": "system_hardware", "name": "System: Hardware Revision", "addr": 33, "type": "holding", "icon": "mdi:chip", "entity_category": EntityCategory.DIAGNOSTIC},
    {"key": "system_modbus_addr", "name": "System: Modbus Address", "addr": 37, "type": "holding", "icon": "mdi:network", "entity_category": EntityCategory.DIAGNOSTIC},
]


# --- Writable setpoints and heat curve (number entities) ------------------------
# ``scale`` converts between the value shown in Home Assistant and the raw
# register value. ``min``/``max`` are in Home Assistant units. A number is shown
# as configuration unless it sets ``entity_category`` to ``None``, which the two
# setpoints of everyday use do.
NUMBER_ENTITIES: Final[list[dict[str, Any]]] = [
    # Registers 11179/11180 are the *room* temperature setpoints of the heating
    # circuit (ECL parameters 11180 and 11181), so the range stops at 40 °C: the
    # controller rejects anything above it, and a flow setpoint would not fit
    # these registers.
    {"name": "Set: Target Comfort", "key": "conf_target_comfort", "address": 11179, "min": 5, "max": 40, "step": 0.5, "icon": "mdi:thermometer-check", "scale": 0.1, "unit": UnitOfTemperature.CELSIUS, "entity_category": None},
    {"name": "Set: Target Setback", "key": "conf_target_setback", "address": 11180, "min": 5, "max": 40, "step": 0.5, "icon": "mdi:thermometer-low", "scale": 0.1, "unit": UnitOfTemperature.CELSIUS, "entity_category": None},
    # The slope is dimensionless: it must not be labelled with a unit.
    {"name": "Curve: Slope", "key": "heat_curve_slope", "address": 11174, "min": 0.1, "max": 2.5, "step": 0.1, "icon": "mdi:chart-line", "scale": 0.1, "unit": None},

    # Heat curve coordinates. Scale 1 because these are whole degrees.
    {"name": "Curve: -30°C", "key": "heat_curve_m30", "address": 11399, "min": 0, "max": 90, "step": 1, "icon": "mdi:chart-bell-curve", "scale": 1, "unit": UnitOfTemperature.CELSIUS},
    {"name": "Curve: -15°C", "key": "heat_curve_m15", "address": 11400, "min": 0, "max": 90, "step": 1, "icon": "mdi:chart-bell-curve", "scale": 1, "unit": UnitOfTemperature.CELSIUS},
    {"name": "Curve: -5°C", "key": "heat_curve_m05", "address": 11401, "min": 0, "max": 90, "step": 1, "icon": "mdi:chart-bell-curve", "scale": 1, "unit": UnitOfTemperature.CELSIUS},
    {"name": "Curve: 0°C", "key": "heat_curve_00", "address": 11402, "min": 0, "max": 90, "step": 1, "icon": "mdi:chart-bell-curve", "scale": 1, "unit": UnitOfTemperature.CELSIUS},
    {"name": "Curve: +5°C", "key": "heat_curve_p05", "address": 11403, "min": 0, "max": 90, "step": 1, "icon": "mdi:chart-bell-curve", "scale": 1, "unit": UnitOfTemperature.CELSIUS},
    {"name": "Curve: +15°C", "key": "heat_curve_p15", "address": 11404, "min": 0, "max": 90, "step": 1, "icon": "mdi:chart-bell-curve", "scale": 1, "unit": UnitOfTemperature.CELSIUS},

    # Pump protection and start temperatures, whole degrees on the controller,
    # so ``scale`` stays 1. The ranges come from the appendix of the Danfoss
    # application guide VI.LG.S6.03 (A247/A347): the pump frost protection is
    # OFF / -10 to 20 °C and the pump start temperature 5 to 40 °C. The OFF
    # value of the frost protection (-11 °C, one step below the minimum) is not
    # offered.
    {"name": "Set: Pump Frost Protection", "key": "conf_pump_frost", "address": 11076, "min": -10, "max": 20, "step": 1, "icon": "mdi:snowflake", "scale": 1, "unit": UnitOfTemperature.CELSIUS},
    {"name": "Set: Pump Start Temperature", "key": "conf_pump_start", "address": 11077, "min": 5, "max": 40, "step": 1, "icon": "mdi:pump", "scale": 1, "unit": UnitOfTemperature.CELSIUS},

    # Demand offset of the DHW circuit (parameter 12017, register 12016). The
    # Danfoss application guide lists its range as "OFF; 1 to 20 K", with OFF
    # stored as 0, one step below the minimum; the factory setting is 3 K for
    # the sub-type the guide describes. The value is added to the heat demand of
    # circuit 1, so it lifts the flow temperature the mixing valve works with.
    # The heating circuit has its own demand offset at register 11016, and the
    # guide is explicit that setting a value on *both* circuits switches the
    # function off.
    {"name": "Set: Demand Offset (DHW)", "key": "conf_demand_offset", "address": 12016, "min": 0, "max": 20, "step": 1, "icon": "mdi:thermometer-plus", "scale": 1, "unit": UnitOfTemperature.KELVIN, "device_group": GROUP_DHW},
    {"name": "Set: Demand Offset (Heating)", "key": "conf_demand_offset_heat", "address": 11016, "min": 0, "max": 20, "step": 1, "icon": "mdi:thermometer-plus", "scale": 1, "unit": UnitOfTemperature.KELVIN},

    # Frost protection of the heating circuit.
    {"name": "Set: Frost Protection (Heating)", "key": "conf_heating_frost", "address": 11092, "min": 5, "max": 40, "step": 1, "icon": "mdi:snowflake", "scale": 1, "unit": UnitOfTemperature.CELSIUS},

    # Summer and winter changeover of the heating circuit (parameters 11392 to
    # 11398, registers 11391 to 11397). The controller stops heating for the
    # summer once the filtered outdoor temperature rises above the winter
    # cut-out, and starts again at the winter date. The filters are the
    # averaging time of that outdoor temperature; the cut-out is OFF / 1 to
    # 50 °C, with OFF stored one step below the minimum, that is 0.
    {"name": "Set: Summer Start Month", "key": "conf_summer_month", "address": 11391, "min": 1, "max": 12, "step": 1, "icon": "mdi:calendar-month", "scale": 1, "unit": None, "coordinator": "settings"},
    {"name": "Set: Summer Start Day", "key": "conf_summer_day", "address": 11392, "min": 1, "max": 31, "step": 1, "icon": "mdi:calendar-today", "scale": 1, "unit": None, "coordinator": "settings"},
    {"name": "Set: Summer Filter", "key": "conf_summer_filter", "address": 11394, "min": 0, "max": 300, "step": 1, "icon": "mdi:filter-variant", "scale": 1, "unit": None, "coordinator": "settings"},
    {"name": "Set: Winter Start Month", "key": "conf_winter_month", "address": 11395, "min": 1, "max": 12, "step": 1, "icon": "mdi:calendar-month", "scale": 1, "unit": None, "coordinator": "settings"},
    {"name": "Set: Winter Start Day", "key": "conf_winter_day", "address": 11396, "min": 1, "max": 31, "step": 1, "icon": "mdi:calendar-today", "scale": 1, "unit": None, "coordinator": "settings"},
    {"name": "Set: Winter Cut-out", "key": "conf_winter_cutoff", "address": 11397, "min": 0, "max": 50, "step": 1, "icon": "mdi:weather-sunny", "scale": 1, "unit": UnitOfTemperature.CELSIUS, "coordinator": "settings"},
    {"name": "Set: Winter Filter", "key": "conf_winter_filter", "address": 11398, "min": 0, "max": 300, "step": 1, "icon": "mdi:filter-variant", "scale": 1, "unit": None, "coordinator": "settings"},

    # Optimisation of the heating circuit (chapter 5.6 of the guide). The ramp
    # function heats up over the given time instead of jumping to the setpoint,
    # the building factor is how strongly the controller reacts to a slow
    # building, and the adaptation time smooths the room temperature influence.
    # All three are OFF when the value is 0.
    {"name": "Set: Ramp Function", "key": "conf_ramp_function", "address": 11012, "min": 0, "max": 99, "step": 1, "icon": "mdi:chart-timeline-variant", "scale": 1, "unit": UnitOfTime.MINUTES, "coordinator": "settings"},
    {"name": "Set: Building Factor", "key": "conf_building_factor", "address": 11013, "min": 0, "max": 59, "step": 1, "icon": "mdi:home-thermometer-outline", "scale": 1, "unit": None, "coordinator": "settings"},
    {"name": "Set: Adaptation Time", "key": "conf_adaptation_time", "address": 11014, "min": 0, "max": 50, "step": 1, "icon": "mdi:timer-sand", "scale": 1, "unit": UnitOfTime.SECONDS, "coordinator": "settings"},

    # Pump and actuator protection. The blocking protection runs the pump and
    # the valve for a moment once a day so they do not seize up over the summer,
    # the run-on keeps the pump going after the heat demand ends, and the motor
    # protection moves the valve periodically while it is idle. The values are
    # OFF / 10 to 59 min for the motor protection; 0 switches it off.
    {"name": "Set: Pump Run-on", "key": "conf_pump_run_on", "address": 11039, "min": 0, "max": 99, "step": 1, "icon": "mdi:pump", "scale": 1, "unit": UnitOfTime.MINUTES, "coordinator": "settings"},
    {"name": "Set: Motor Protection (Heating)", "key": "conf_motor_protection", "address": 11173, "min": 0, "max": 59, "step": 1, "icon": "mdi:engine", "scale": 1, "unit": UnitOfTime.MINUTES, "coordinator": "settings"},
    {"name": "Set: Min. Impulse (Heating)", "key": "conf_min_impulse", "address": 11188, "min": 2, "max": 50, "step": 1, "icon": "mdi:valve", "scale": 1, "unit": None, "coordinator": "settings"},

    # Return temperature limit (chapter 5.4). The two differences are the
    # amount the limit may be raised and lowered and are OFF at 0, the delay is
    # how long a violation has to last before the controller reacts, and the
    # lowest temperature is the floor the limit may not drop below.
    {"name": "Set: Return Limit Upper Difference", "key": "conf_return_diff_upper", "address": 11146, "min": 0, "max": 30, "step": 1, "icon": "mdi:arrow-up-bold-outline", "scale": 1, "unit": UnitOfTemperature.KELVIN, "coordinator": "settings"},
    {"name": "Set: Return Limit Lower Difference", "key": "conf_return_diff_lower", "address": 11147, "min": 0, "max": 30, "step": 1, "icon": "mdi:arrow-down-bold-outline", "scale": 1, "unit": UnitOfTemperature.KELVIN, "coordinator": "settings"},
    {"name": "Set: Return Limit Delay", "key": "conf_return_delay", "address": 11148, "min": 1, "max": 99, "step": 1, "icon": "mdi:timer-outline", "scale": 1, "unit": UnitOfTime.MINUTES, "coordinator": "settings"},
    {"name": "Set: Return Limit Lowest Temperature", "key": "conf_return_lowest", "address": 11149, "min": 10, "max": 50, "step": 1, "icon": "mdi:thermometer-low", "scale": 1, "unit": UnitOfTemperature.CELSIUS, "coordinator": "settings"},

    # The parallel operation lets the DHW circuit draw heat while the heating
    # circuit keeps running, and is OFF at 0.
    {"name": "Set: Parallel Operation", "key": "conf_parallel_operation", "address": 11042, "min": 0, "max": 99, "step": 1, "icon": "mdi:call-split", "scale": 1, "unit": UnitOfTemperature.KELVIN, "coordinator": "settings"},

    # --- Domestic hot water circuit ------------------------------------------
    # The differences are relative to the DHW setpoint: the charge difference
    # lifts the tank above it, the stop difference is how far past the setpoint
    # charging continues, and the start difference is how far the tank may fall
    # below it before charging starts again (always negative).
    {"name": "Set: Circ Pump Frost Protection", "key": "conf_pump_circ_frost", "address": 12075, "min": -10, "max": 20, "step": 1, "icon": "mdi:snowflake", "scale": 1, "unit": UnitOfTemperature.CELSIUS, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Return Temperature (DHW)", "key": "conf_dhw_return_limit", "address": 12029, "min": 10, "max": 110, "step": 1, "icon": "mdi:arrow-left-bold-outline", "scale": 1, "unit": UnitOfTemperature.CELSIUS, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Max Charge Temperature", "key": "conf_dhw_max_charge", "address": 12151, "min": 10, "max": 110, "step": 1, "icon": "mdi:water-boiler", "scale": 1, "unit": UnitOfTemperature.CELSIUS, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Charge Difference", "key": "conf_dhw_charge_diff", "address": 12192, "min": 1, "max": 50, "step": 1, "icon": "mdi:water-plus", "scale": 1, "unit": UnitOfTemperature.KELVIN, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Stop Difference", "key": "conf_dhw_stop_diff", "address": 12193, "min": -50, "max": 50, "step": 1, "icon": "mdi:water-minus", "scale": 1, "unit": UnitOfTemperature.KELVIN, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Start Difference", "key": "conf_dhw_start_diff", "address": 12194, "min": -50, "max": -1, "step": 1, "icon": "mdi:water-plus", "scale": 1, "unit": UnitOfTemperature.KELVIN, "device_group": GROUP_DHW, "coordinator": "settings"},

    # Charging window and circulation of the DHW circuit (chapter 5.10). The
    # maximum charging time stops a charge that runs too long, the blocking time
    # is the pause after it, and the pump start temperature is the flow
    # temperature the tank has to see before the charging pump runs.
    {"name": "Set: Max. DHW Time", "key": "conf_dhw_max_time", "address": 12043, "min": 0, "max": 100, "step": 1, "icon": "mdi:timer-lock-outline", "scale": 1, "unit": UnitOfTime.MINUTES, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: DHW Blocking Time", "key": "conf_dhw_block_time", "address": 12044, "min": 1, "max": 250, "step": 1, "icon": "mdi:timer-pause-outline", "scale": 1, "unit": UnitOfTime.MINUTES, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: DHW Pump Start Temperature", "key": "conf_dhw_pump_start", "address": 12049, "min": 5, "max": 40, "step": 1, "icon": "mdi:pump", "scale": 1, "unit": UnitOfTemperature.CELSIUS, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: DHW Circulation Delay", "key": "conf_dhw_circ_delay", "address": 12058, "min": 0, "max": 30, "step": 1, "icon": "mdi:timer-sand", "scale": 1, "unit": UnitOfTime.MINUTES, "device_group": GROUP_DHW, "coordinator": "settings"},

    # Motor protection and valve control loop of the DHW circuit. The flow
    # temperature adaptation time (parameter 12068) exists only on A247.3 and
    # A347.2, so A247.1 does not expose it.
    {"name": "Set: Motor Protection (DHW)", "key": "conf_dhw_motor_protection", "address": 12173, "min": 0, "max": 59, "step": 1, "icon": "mdi:engine", "scale": 1, "unit": UnitOfTime.MINUTES, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: DHW Valve Xp", "key": "conf_dhw_valve_xp", "address": 12183, "min": 5, "max": 250, "step": 1, "icon": "mdi:tune-variant", "scale": 1, "unit": UnitOfTemperature.KELVIN, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: DHW Valve Tn", "key": "conf_dhw_valve_tn", "address": 12184, "min": 1, "max": 999, "step": 1, "icon": "mdi:tune-variant", "scale": 1, "unit": UnitOfTime.SECONDS, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: DHW Valve Runtime", "key": "conf_dhw_valve_runtime", "address": 12185, "min": 5, "max": 250, "step": 1, "icon": "mdi:timer-sand", "scale": 1, "unit": UnitOfTime.SECONDS, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: DHW Valve Neutral Zone", "key": "conf_dhw_valve_nz", "address": 12186, "min": 1, "max": 9, "step": 1, "icon": "mdi:tune-variant", "scale": 1, "unit": UnitOfTemperature.KELVIN, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Min. Impulse (DHW)", "key": "conf_dhw_min_impulse", "address": 12188, "min": 2, "max": 50, "step": 1, "icon": "mdi:valve", "scale": 1, "unit": None, "device_group": GROUP_DHW, "coordinator": "settings"},

    # The antibacterial function of the DHW circuit (parameters 12122 to 12125,
    # registers 12121 to 12124), described in chapter 5.13 of the guide: on the
    # chosen weekdays the tank is held at the disinfection temperature for the
    # set duration. The weekday register is a bitmask, Monday 1 to Sunday 64,
    # and 0 switches the function off. The start time counts half hours from
    # midnight (0 to 47), so it is shown in hours; the temperature is OFF / 10
    # to 110 °C, where 0 is OFF.
    {"name": "Set: Disinfection Weekdays", "key": "conf_disinfection_days", "address": 12121, "min": 0, "max": 127, "step": 1, "icon": "mdi:calendar-week", "scale": 1, "unit": None, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Disinfection Start", "key": "conf_disinfection_start", "address": 12122, "min": 0, "max": 23.5, "step": 0.5, "icon": "mdi:clock-start", "scale": 0.5, "unit": UnitOfTime.HOURS, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Disinfection Duration", "key": "conf_disinfection_duration", "address": 12123, "min": 10, "max": 600, "step": 10, "icon": "mdi:timer-outline", "scale": 1, "unit": UnitOfTime.MINUTES, "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Set: Disinfection Temperature", "key": "conf_disinfection_temp", "address": 12124, "min": 0, "max": 110, "step": 1, "icon": "mdi:water-thermometer", "scale": 1, "unit": UnitOfTemperature.CELSIUS, "device_group": GROUP_DHW, "coordinator": "settings"},

    # --- Controller ----------------------------------------------------------
    # How long a power failure may last before the controller stops on its own
    # clock. It is a system setting, so it belongs next to the polling intervals.
    {"name": "Set: Power Failure Duration", "key": "conf_outage_duration", "address": 10513, "min": 5, "max": 3000, "step": 5, "icon": "mdi:power-plug-off", "scale": 1, "unit": UnitOfTime.MINUTES, "device_group": GROUP_CONFIGURATION, "coordinator": "settings"},
]


# --- Switches -------------------------------------------------------------------
# Parameters the controller stores as OFF or ON. They are written like the
# numbers, but a switch reads better than a slider with two positions. The
# factory setting is noted in the comment because it is what a fresh controller
# reports.
SWITCH_ENTITIES: Final[list[dict[str, Any]]] = [
    # Blocking protection runs pump and valve once a day so they do not seize up
    # (factory: pump on, valve off).
    {"name": "Switch: Blocking Protection P", "key": "sw_blocking_protection_p", "address": 11021, "icon": "mdi:pump", "coordinator": "settings"},
    {"name": "Switch: Blocking Protection V", "key": "sw_blocking_protection_v", "address": 11022, "icon": "mdi:valve", "coordinator": "settings"},
    # Optimised stop ends heating before the setback period starts (factory: on).
    {"name": "Switch: Optimised Stop", "key": "sw_optimised_stop", "address": 11025, "icon": "mdi:stop-circle-outline", "coordinator": "settings"},
    # Switches the heating circuit pump off entirely (factory: off).
    {"name": "Switch: Pump Off (Heating)", "key": "sw_pump_off_heating", "address": 11020, "icon": "mdi:pump-off", "coordinator": "settings"},
    # Priority of the return temperature limit over the flow demand (factory: off).
    {"name": "Switch: Priority (Return Limit)", "key": "sw_priority_return_limit", "address": 11084, "icon": "mdi:priority-high", "coordinator": "settings"},
    # Lets the DHW circuit demand heat from the heating circuit (factory: off).
    {"name": "Switch: Pump Demand (Heating)", "key": "sw_pump_demand_heating", "address": 11049, "icon": "mdi:pump", "coordinator": "settings"},

    # Circulation control and circulation pump of the DHW circuit
    # (factory: both off).
    {"name": "Switch: Circulation Temperature Control", "key": "sw_circulation_control", "address": 12053, "icon": "mdi:thermometer-lines", "device_group": GROUP_DHW, "coordinator": "settings"},
    {"name": "Switch: Circulation Pump Control", "key": "sw_circulation_pump", "address": 12054, "icon": "mdi:pump", "device_group": GROUP_DHW, "coordinator": "settings"},

    # Controller-wide switches. "Broadcast setpoint" sends the flow setpoint to
    # the subordinate controllers of a system with several of them (chapter 7.3);
    # "Continue application" resumes the application after the key was removed;
    # "Screed drying" starts the floor drying programme of chapter 5.9.
    {"name": "Switch: Broadcast Setpoint (Heating)", "key": "sw_broadcast_setpoint_heating", "address": 11499, "icon": "mdi:broadcast", "device_group": GROUP_CONFIGURATION, "coordinator": "settings"},
    {"name": "Switch: Broadcast Setpoint (DHW)", "key": "sw_broadcast_setpoint_dhw", "address": 12499, "icon": "mdi:broadcast", "device_group": GROUP_CONFIGURATION, "coordinator": "settings"},
    {"name": "Switch: Continue Application", "key": "sw_continue_application", "address": 10911, "icon": "mdi:play-circle-outline", "device_group": GROUP_CONFIGURATION, "coordinator": "settings"},
    {"name": "Switch: Screed Drying", "key": "sw_screed_drying", "address": 11909, "icon": "mdi:heating-coil", "device_group": GROUP_CONFIGURATION, "coordinator": "settings"},
]


# --- Polling interval controls --------------------------------------------------
# ``coordinator`` names the coordinator attribute on the runtime data.
# ``key`` is deliberately left at its original value, even though the naming is
# inconsistent: it is part of the entity's unique id, and changing it would
# orphan the interval entities of existing installs.
INTERVAL_ENTITIES: Final[list[dict[str, Any]]] = [
    # ``entity_id`` is the id these sliders had on the Configuration device.
    # Keeping it explicit preserves the id now that they live on the Polling
    # Intervals device.
    {"key": "interval_fast", "name": "Interval: Status", "entity_id": "number.configuration_interval_status", "device_group": GROUP_POLLING, "coordinator": "status", "default": DEFAULT_INTERVAL_STATUS, "icon": "mdi:timer-refresh", "category": EntityCategory.CONFIG, "min": 15, "max": 600, "step": 5},
    {"key": "interval_temp", "name": "Interval: Temperature", "entity_id": "number.configuration_interval_temperature", "device_group": GROUP_POLLING, "coordinator": "temperature", "default": DEFAULT_INTERVAL_TEMPERATURE, "icon": "mdi:timer-refresh", "category": EntityCategory.CONFIG, "min": 15, "max": 600, "step": 5},
    # Settings change rarely, so the ceiling is an hour rather than 10 minutes.
    {"key": "interval_settings", "name": "Interval: Settings", "entity_id": "number.configuration_interval_settings", "device_group": GROUP_POLLING, "coordinator": "settings", "default": DEFAULT_INTERVAL_SETTINGS, "icon": "mdi:timer-refresh", "category": EntityCategory.CONFIG, "min": 60, "max": 3600, "step": 30},
]


#: Sensor groups paired with their coordinator and default interval.
SENSOR_GROUPS: Final[tuple[tuple[str, list[dict[str, Any]], int], ...]] = (
    ("status", SENSORS_STATUS, DEFAULT_INTERVAL_STATUS),
    ("temperature", SENSORS_TEMPERATURE, DEFAULT_INTERVAL_TEMPERATURE),
    ("settings", SENSORS_SETTINGS, DEFAULT_INTERVAL_SETTINGS),
)


# --- Weekly program (time program) ----------------------------------------------
# The comfort periods of the weekly program are not application parameters, so
# the Danfoss A247 guide documents the menu (chapter 3.7) but not the addresses:
# the program lives in a controller-wide block. The layout used here is the one
# the ecl310-modbus project verified on hardware - circuit n starts at parameter
# 3010 + 100 * n, and a weekday owns ten addresses of which the first six carry
# three periods, the start and the stop of each. The four addresses between two
# weekdays are not answered at all, so every weekday has to be read as a block of
# its own. A value is the time of day as HHMM from 0 to 2400, and an unused
# period carries the same start and stop.
DEFAULT_INTERVAL_SCHEDULE: Final = 900

SCHEDULE_PERIODS: Final = 3

#: Weekday labels in register order, Monday first.
SCHEDULE_DAYS: Final[tuple[str, ...]] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

#: Circuits that carry a weekly program, as (label, circuit number).
#: A247.1 also schedules the DHW circulation pump P3 (``Schedule circ. P``) at
#: circuit 3, parameter 3310 ff.
SCHEDULE_CIRCUITS: Final[tuple[tuple[str, int], ...]] = (
    ("Heating", 1),
    ("DHW", 2),
    ("Circulation Pump P3", 3),
)

#: P330.7 has two heating circuits and no hot water circuit. Their programs sit at
#: 3110 ff. (heating circuit 1) and 3210 ff. (heating circuit 2), the same block
#: layout as above. Each circuit has a device of its own, whose name already
#: says which circuit it is, so the entity names carry no label.
SCHEDULE_CIRCUITS_P330_7: Final[tuple[tuple[str, int], ...]] = (
    ("", 1),
    ("", 2),
)


def schedule_register(circuit: int, day: int, period: int, *, stop: bool) -> int:
    """Return the register holding one boundary of the weekly program.

    Danfoss numbers the block as parameters - circuit 1 starts at 3110 - and a
    parameter is addressed one below its number, as everywhere else.
    """
    parameter = 3010 + 100 * circuit + 10 * day + 2 * (period - 1)
    return parameter + int(stop) - 1


def schedule_registers(circuit: int) -> list[tuple[str, int]]:
    """Return ``(data key, register)`` for every boundary of one circuit."""
    registers: list[tuple[str, int]] = []
    for day in range(len(SCHEDULE_DAYS)):
        for period in range(1, SCHEDULE_PERIODS + 1):
            start = schedule_register(circuit, day, period, stop=False)
            registers.append((_schedule_key(circuit, day, period, "start"), start))
            registers.append((_schedule_key(circuit, day, period, "stop"), start + 1))
    return registers


def schedule_period_keys(circuit: int, day: int) -> list[tuple[str, str]]:
    """Return the (start, stop) data keys of each period of one weekday."""
    return [
        (
            _schedule_key(circuit, day, period, "start"),
            _schedule_key(circuit, day, period, "stop"),
        )
        for period in range(1, SCHEDULE_PERIODS + 1)
    ]


def _schedule_key(circuit: int, day: int, period: int, part: str) -> str:
    """Name one boundary so it cannot collide with a parameter key."""
    return f"sched_c{circuit}_d{day}_p{period}_{part}"


def schedule_entity_name(*parts: str) -> str:
    """Join the parts of a schedule entity name, leaving out the empty ones."""
    return " ".join(part for part in parts if part)


def schedule_legacy_entity_id(domain: str, name: str) -> str:
    """Return the entity id the entity had while on the Configuration device."""
    return f"{domain}.configuration_{slugify(name)}"


def _schedule_time_entities(
    circuits: tuple[tuple[str, int], ...] = SCHEDULE_CIRCUITS,
    days: tuple[str, ...] = SCHEDULE_DAYS,
    groups: Mapping[int, str] | None = None,
    preserve_configuration_id: bool = False,
) -> list[dict[str, Any]]:
    """Return one entry per start and stop of the weekly program.

    Each boundary is a register of its own, so each becomes a time entity: six
    of them make a row of the table a dashboard shows, and the day sensor stays
    as the one-line summary of that row.
    """
    entities: list[dict[str, Any]] = []
    for label, circuit in circuits:
        for day, day_label in enumerate(days):
            for period in range(1, SCHEDULE_PERIODS + 1):
                start = schedule_register(circuit, day, period, stop=False)
                for part, address in (("start", start), ("stop", start + 1)):
                    name = schedule_entity_name(
                        "Schedule:", label, day_label, f"P{period}", part.title()
                    )
                    config: dict[str, Any] = {
                        "key": _schedule_key(circuit, day, period, part),
                        "name": name,
                        # One key for the three periods; the period number is a
                        # placeholder of the translation.
                        "translation_key": "_".join(
                            word.lower().replace(" ", "_")
                            for word in ("schedule", label, day_label, part)
                            if word
                        ),
                        "address": address,
                        "circuit": circuit,
                        "day": day,
                        "period": period,
                        "part": part,
                        "coordinator": "schedule",
                        "device_group": (groups or {}).get(circuit, GROUP_CONFIGURATION),
                    }
                    if preserve_configuration_id:
                        config["entity_id"] = schedule_legacy_entity_id(
                            "time", name
                        )
                    entities.append(config)
    return entities


#: A247.1 puts each weekly program on a schedule device of its own.
SCHEDULE_GROUPS_A247_1: Final[dict[int, str]] = {
    1: GROUP_SCHEDULE_HEATING,
    2: GROUP_SCHEDULE_DHW,
    3: GROUP_SCHEDULE_CIRCULATION,
}

#: A230.1 has the heating program and the Relay P2 program, day sensors only.
SCHEDULE_GROUPS_A230_1: Final[dict[int, str]] = {
    1: GROUP_SCHEDULE_HEATING,
    2: GROUP_SCHEDULE_RELAY_P2,
}

#: The boundaries of the weekly program as editable time entities.
SCHEDULE_TIME_ENTITIES: Final[list[dict[str, Any]]] = _schedule_time_entities(
    groups=SCHEDULE_GROUPS_A247_1,
    preserve_configuration_id=True,
)

#: The same for P330.7: both heating circuits, each on the device of its circuit.
SCHEDULE_GROUPS_P330_7: Final[dict[int, str]] = {
    1: GROUP_CIRCUIT_1,
    2: GROUP_CIRCUIT_2,
}
SCHEDULE_TIME_ENTITIES_P330_7: Final[list[dict[str, Any]]] = _schedule_time_entities(
    SCHEDULE_CIRCUITS_P330_7, groups=SCHEDULE_GROUPS_P330_7
)

