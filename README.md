# Danfoss ECL 310 for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Open this repository in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=acdcnow&repository=Danfoss-ECL-310-for-Home-Assistant&category=integration)
[![Maintainer](https://img.shields.io/badge/maintainer-acdcnow-blue)](https://github.com/acdcnow)
[![Version](https://img.shields.io/badge/version-1.8.2-orange)]()
<!-- ha-marketplace:exclude-end -->

![Danfoss ECL 310](custom_components/danfoss_ecl310/brand/logo.png)

A custom integration for Home Assistant that monitors and controls a Danfoss ECL Comfort 310
district heating controller over Modbus TCP. Three applications are supported, **A247.1** (default),
**P330.7** and **A230.1**, selected when the integration is added.

## Features

- **Shared Modbus connection.** The integration uses Home Assistant's own Modbus integration instead
  of opening a socket of its own, so other Modbus clients can share the controller's single session.
- **Batched polling.** Contiguous registers are read as one block, keeping traffic on the bus low.
- **Independent polling groups.** Status, temperature and settings data are polled at separate,
  adjustable intervals.
- **Entities grouped by function.** The controller carries the identity; Controls, Sensors, Pumps,
  the schedule devices, Polling Intervals, Configuration and Diagnostics each hold their own
  entities, so the Configuration page is not flooded by 155 weekly-program and polling entities.
  P330.7 adds a device per circuit and one for the M-Bus meters.
- **Bidirectional.** Temperatures, operating modes, circuit states, pump and valve states, limits and
  system information are read; setpoints, the heat curve, the DHW charging settings, the weekly
  program and, on P330.7, the operating mode are written back to the controller.
- **Clear error handling.** A rejected write raises a visible error, and an unreachable controller
  marks its entities unavailable without flooding the log.
- **Localized.** English, German, Spanish, French and Italian.

## Requirements

- Home Assistant **2026.11.0 or newer**, including 2026.12.
- The built-in **Modbus** integration, installed automatically as a dependency. It needs no YAML
  configuration of its own.
- Network access to the controller, port 502 by default.

The controller is always addressed on Modbus unit 254, which Danfoss fixes for the ECL 310, so the
unit is not part of the setup form.

## Supported applications

| Application | Circuits | Entities |
| --- | --- | --- |
| **A247.1** | One heating circuit, one DHW circuit and the DHW circulation pump P3 | 69 register sensors, 21 weekly-program sensors, 3 valve movement sensors, 53 number entities, 12 switch entities, 126 weekly-program time entities, 3 polling interval entities, 1 alarm indicator |
| **P330.7** | A master circuit with two heating circuits, no DHW | 91 sensors, 14 weekly-program sensors, 3 valve movement sensors, 4 number entities, 2 select entities, 84 weekly-program time entities, 3 polling interval entities, 1 alarm indicator |
| **A230.1** | One heating circuit, no DHW | 54 register sensors, 14 weekly-program sensors, 1 valve movement sensor, 9 number entities, 3 polling interval entities, 1 alarm indicator |

An entry created before the application became selectable carries no
application value and is treated as A247.1, so existing installs need no migration and keep their
entity IDs.

Setup reads the application from the controller (registers 2059 to 2062: letter, number, subtype and
version, for example P330.7 V03) and suggests the matching profile. The version is shown but not
compared. P330.7 and A230.1 are accepted for their own application only. A247.1 can also be used for
an application without a profile, but not for one that has its own. If another application is loaded
later, a repair issue says so.

The application is fixed for the life of an entry, because the entities are created from its register
map: reconfigure changes the address only, and refuses a controller that runs another application.

Application notes:

- P330.7 was verified on one controller with firmware 2.04 and application version 3. Other P330
  subtypes are not covered; adding one means adding a profile in `applications.py`.
- A230.1 was verified on one controller with firmware 2.00 and application version 8, subtype 1 only.
  Relay P2 is not a circuit pump here: it follows Schedule 2. The weekly programs are shown by the day
  sensors only; writing them with `import_weekly_program` has not been tested on this application. The
  optional sensors S2, S4 and the ECA room unit are disabled by default.
- The optional P330.7 room sensors S13/S14 and the ECA 30 room unit are disabled by default. An
  unconnected temperature input reports the controller's 192.00 °C "no sensor" marker, which its
  own display shows as `--`; Home Assistant shows such a sensor as `unknown` instead of 192.0 °C.
- Valve movement is reported by the controller as pulses of about a second, so at the default polling
  interval the movement sensors mostly read `stop`. This applies to both applications.
- On A247.1, registers `11179`/`11180` are the room temperature setpoints of the heating circuit, not
  flow setpoints, so `Set: Target Comfort` and `Set: Target Setback` are limited to 5-40 °C, the range
  the controller itself accepts. The two registers next to them (`11181`/`11182`) are the max./min.
  room temperature influence, which is why the sensors are named `Limit: Room Influence Max` and
  `Limit: Room Influence Min`; existing installs keep the entity ids they were created with. See
  issues #4 and #5.
- Issue #4 asked about the scaling and permitted range of `Set: Pump Frost Protection`. Both are
  settled by the appendix of the Danfoss application guide VI.LG.S6.03: the parameter is whole degrees
  in the range OFF / -10 to 20 °C, and the pump start temperature is 5 to 40 °C. The entities now use
  exactly those ranges.
- The A247.1 demand offset (register `12016`, Danfoss parameter `12017`) is documented in the same
  guide as OFF / 1 to 20 K, where OFF is stored as 0. Its value is added to the heat demand of
  circuit 1. The guide is equally explicit that setting a value on *both* demand offsets - the DHW
  circuit's `12016` and the heating circuit's `11016` - switches the function off, so only one of the
  two may carry a value. Whole kelvin; if `Set: Demand Offset (DHW, Read)` shows ten times what the
  controller's own display shows, the register counts tenths after all.
- The A247.1 additions since 1.4.0-beta.2 (circuit states, return temperature limit, valve control
  loop, DHW charging settings) follow the parameter-minus-one rule and the setting ranges printed in
  the appendix of the Danfoss application guide VI.LG.S6.03. Feedback from a real A247.1 controller
  (issue #13) confirmed that the return limit in force at register `11254` is in hundredths of a
  degree and that the weekly program reads back correctly. The guide's Low Y / High Y parameters
  (11609/11610) are A347-only and Flow T adapt time (12068) is A247.3/A347.2-only, so those three
  entities were removed from the A247.1 profile in 1.5.1. Compare the other new values with the
  controller's own display before changing them.

## Installation

<!-- ha-marketplace:exclude-start -->

### Marketplace

The Marketplace is part of Home Assistant 2026.11 and newer.

1. Open the Marketplace in Home Assistant.
2. Search for **Danfoss ECL 310**. If the repository is not in the catalog yet, open the link in the
   badge above and add it as a custom repository.
3. Install the integration and restart Home Assistant when asked.

### Manual

1. Download the `custom_components/danfoss_ecl310` folder from this repository.
2. Copy it into your Home Assistant `config/custom_components/` directory.
3. Restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

## Configuration

1. Go to **Settings** > **Devices & Services**.
2. Choose **Add integration** and search for **Danfoss ECL 310**.
3. Enter the IP address of the controller. It is shown on the controller under **Menu** > **System** >
   **Ethernet**. Give the controller a fixed address in your router so it does not change.
4. Optionally change the name, then submit.
5. Confirm the application the integration found on the controller.

If the controller does not report its application, select the one it shows on the display. If there is
no profile for it yet, setup says so and offers A247.1 as the closest one. Some values are missing or
wrong then, so do not change settings from Home Assistant, and open an issue with the diagnostics
file.

The connection is verified before the entry is created. If it fails, the form says whether there was
no connection, no answer in time or an answer that does not fit an ECL 310. To point an existing entry at a new address,
use **Reconfigure** on the integration's menu. Several controllers can be added; each appears as its
own device. A controller is recognised by its serial number, so adding a known one again under a new
address updates its entry instead of creating a second one.

## Entities

### Measurements

- **Measurements.** A247.1 reads outdoor S1, DHW return S2, flow S3, DHW flow S4, heating return S5,
  upper DHW storage S6, the calculated flow target, the return limit the controller is currently
  applying, the accumulated outdoor temperature, the reference place and, disabled by default, the
  room temperature of an ECA 30 room unit (unknown while no room unit is connected). P330.7 reads
  outdoor S1, master flow and return S3/S5, circuit 1 flow and return S4/S6, circuit 2 flow and
  return S9/S7, both flow targets, the accumulated outdoor temperature and the optional room
  sensors.
- **Operating modes and circuit states** of the heating and DHW circuits. The mode says how a circuit
  is run, the state says where it sits in its weekly program (setback, pre-comfort, comfort,
  pre-setback). On P330.7 each heating circuit has its own mode sensor.
- **Pumps and valves.** Pumps P1 to P3, valve outputs M1 to M3, the manual override registers, and a
  derived movement sensor per valve (`opening`, `closing`, `stop`).
- **Limits and settings.** Flow minimum and maximum, summer cut-out, frost protection, the return
  temperature limit and its curve, the room and return influence, the valve control loop (`Xp`, `Tn`,
  run time, neutral zone), auto saving, heat-up boost, DHW priority and the DHW charging settings
  (return limit, maximum charge temperature, charge/stop/start difference), plus the read-back of every
  writable setpoint. A247.1 also reads the DHW demand offset.
- **Heat curve.** The six curve points and the slope, for A247.1 and for both P330.7 heating
  circuits.
- **Weekly program (A247.1 and P330.7).** On A247.1 three programs - heating (circuit 1), DHW
  (circuit 2) and the DHW circulation pump P3 (circuit 3); on P330.7 the two heating circuits. Seven
  sensors per circuit, one per weekday, show the comfort periods programmed for that day as a time
  range (`06:00-20:00`), `off` when the day has none, and every period again in the `period_1` to
  `period_3` attributes. The periods themselves are editable, see
  [Editing the weekly program](#editing-the-weekly-program). Reading the schedule needs the
  controller to answer a register block described below; if it does not, only these entities stay
  unavailable.
- **Alarm.** One binary sensor shows whether the controller reports an alarm. Its `active_alarms`
  attribute lists the numbers of the active alarms (1 to 32). What a number means depends on the
  application; the controller's alarm menu shows it. The controller only raises alarms for what it is
  set to monitor. The integration reads alarms and never clears them.
- **System information.** Serial number, firmware, hardware revision, Modbus address and application
  key. P330.7 also reads the application subtype and version, and the serial number as a full 32-bit
  value.
- **M-Bus meters (P330.7).** Energy, power, flow, volume and supply/return temperature for meters 1
  and 2. The energy sensors use `total_increasing`, so they can be used in the Energy dashboard.

### Writable values

Heating circuit:

| Value | A247.1 | P330.7 |
| --- | --- | --- |
| Comfort and setback setpoints | Yes, 5-40 °C | Yes, 5-40 °C |
| Heat curve slope and six points | Yes | Slope read-only |
| Pump frost protection and start temperature | Yes, -10 to 20 °C / 5-40 °C | Read-only |
| Frost protection of the heating circuit | Yes, 5-40 °C | - |
| Demand offset | Yes, OFF or 1-20 K | - |
| Summer and winter changeover, with filters | Yes, month 1-12, day 1-31, OFF or 1-50 °C | - |
| Optimisation: ramp function, building factor, adaptation time | Yes, OFF or 1-99 min / 10-59 / OFF or 1-50 s | - |
| Pump run-on, motor protection, minimum impulse | Yes, 0-99 min / OFF or 10-59 min / 2-50 | - |
| Return limit differences, delay and lowest temperature | Yes, OFF or 1-30 K / 1-99 min / 10-50 °C | - |
| Parallel operation | Yes, OFF or 1-99 K | - |
| Blocking protection P and V, optimised stop, pump off | Switch | - |
| Priority of the return limit, pump demand | Switch | - |
| Operating mode per circuit | Read-only sensor | Select: Schedule, Comfort, Setback, Frost protection |

Domestic hot water circuit:

| Value | A247.1 | P330.7 |
| --- | --- | --- |
| Setpoints, return limit and maximum charge temperature | Yes, 10-110 °C | - |
| Charge, stop and start difference | Yes, -50 to 50 K | - |
| Maximum charging time and blocking time | Yes, OFF or 1-100 min / 1-250 min | - |
| Pump start temperature and circulation delay | Yes, 5-40 °C / 0-30 min | - |
| Adaptation time, motor protection, minimum impulse | Yes, OFF or 1-50 s / OFF or 10-59 min / 2-50 | - |
| Valve control loop | Yes, Xp 5-250 K, Tn 1-999 s, run time 5-250 s, neutral zone 1-9 K | - |
| Circulation temperature and pump control | Switch | - |
| Antibacterial function | Yes, weekdays, start, duration and temperature | - |
| Circulation pump frost protection | Yes, -10 to 20 °C | - |

Controller:

| Value | A247.1 | P330.7 |
| --- | --- | --- |
| Power failure duration | Yes, 5-3000 min | - |
| Broadcast of the flow setpoint, continue application, screed drying | Switch | - |

A demand offset of 0 is the controller's OFF. Only one of the two demand offsets may carry a value:
with a value on both circuits the controller switches the function off.

The summer/winter parameters are the dates on which the controller changes between summer and winter
operation, and the winter cut-out is the filtered outdoor temperature at which heating is switched off
for the summer; 0 is OFF. The antibacterial function is Danfoss's *LEGIO Desinfektion*: on the chosen
weekdays the DHW tank is held at the set temperature for the set duration. Its weekday register is a
bitmask (Monday 1, Tuesday 2, Wednesday 4, Thursday 8, Friday 16, Saturday 32, Sunday 64, 0 = off),
the start time counts half hours from midnight, and the temperature runs from 10 to 110 °C with 0
meaning off.

Every parameter whose range starts above 1 uses 0 for OFF, which is the value the controller itself
stores for it. The parameters with a documented gap below their minimum - the building factor (10-59)
and the motor protection (10-59 min) - accept 0 for OFF and their documented range, nothing in
between.

Writes go to the holding register behind the entity. A rejected write raises an error in Home
Assistant, and the new value is shown immediately and confirmed by the next poll.

### Editing the weekly program

The weekly program is a table of seven days with three comfort periods each. A247.1 has three
programs: heating (circuit 1), DHW (circuit 2) and the DHW circulation pump P3 (circuit 3, the
controller's `Schedule circ. P` menu); P330.7 has two heating circuits. The controller stores every
start and every stop in a register of its own, and each of those registers is a `time` entity,
42 per circuit, so the table is edited cell by cell.

| Cell | Entity |
| --- | --- |
| Heating, Monday, period 1 start | `time.configuration_schedule_heating_monday_p1_start` |
| Heating, Monday, period 1 stop | `time.configuration_schedule_heating_monday_p1_stop` |
| Heating, Monday, periods 2 and 3 | `..._p2_start`, `..._p2_stop`, `..._p3_start`, `..._p3_stop` |
| DHW, Monday, period 1 start | `time.configuration_schedule_dhw_monday_p1_start` |
| Circulation pump P3, Monday, period 1 start | `time.configuration_schedule_circulation_pump_p3_monday_p1_start` |

On **P330.7** the two heating circuits each keep their program on their own device, so the entity
ID carries the device name instead of a circuit label, for example
`time.heating_circuit_1_schedule_monday_p1_start` and `time.heating_circuit_2_schedule_monday_p1_start`.
The programs sit at parameters 3110 ff. (circuit 1), 3210 ff. (circuit 2) and 3310 ff. (circuit 3);
the `circuit` field of `import_weekly_program` is 1, 2 or 3 on A247.1 (heating, DHW, circulation
pump P3) and 1 or 2 on P330.7 (heating circuits 1 and 2).

On **A247.1** each weekly program has a schedule device of its own: **Heating Schedule**,
**DHW Schedule** and **Circulation Pump P3 Schedule**. Each carries the seven day sensors and the
42 editable time cells of its circuit. The entity names (`Schedule: Heating Monday ...`),
unique IDs and `configuration_...` entity IDs stay unchanged; only the child device they belong to
changes, so existing dashboards and automations keep working.

The weekday order of the registers follows the Danfoss communication description, which starts the
week on Monday at 3110 (3120 is Tuesday, 3170 Sunday). On one P330.7 the controller's web interface
labels the same cells with parameter numbers one weekday higher (Monday shown as 3120/3121), but the
day names agree: changing the cell the interface calls Monday changed `Schedule: Monday` in Home
Assistant. The interface's parameter numbers are therefore off by one day; go by the day names. If
your controller turns out to start the week on another day, set `schedule_days` of the P330.7 profile
in `applications.py`.

The pattern is `time.configuration_schedule_<circuit>_<day>_p<period>_<start|stop>`, with `<circuit>`
`heating`, `dhw` or `circulation_pump_p3`, `<day>` a weekday in lower case and `<period>` 1 to 3. The
`configuration_` prefix is kept explicitly on A247.1 even though the schedules now live on their own
schedule devices, so the entity IDs stay stable; if you renamed the entity, see
[Device layout](#device-layout).

On A247.1 all 126 cells live on the three schedule devices; the day sensor next to them on the same
device (`sensor.configuration_schedule_heating_monday`, and likewise `..._dhw_...` and
`..._circulation_pump_p3_monday`) stays as the one-line summary of the row and carries `period_1` to
`period_3` in its attributes. On P330.7 each circuit's 42 cells and its day sensors live on that
circuit's device, for example `time.heating_circuit_1_schedule_monday_p1_start` and
`sensor.heating_circuit_1_schedule_monday`.

#### Fill the table cell by cell

1. Open **Settings** > **Devices & Services** > **Danfoss ECL 310** and pick the schedule device:
   **Heating Schedule**, **DHW Schedule** or **Circulation Pump P3 Schedule** on A247.1, or the
   **Heating Circuit 1** / **Heating Circuit 2** device on P330.7.
2. Open a cell, for example *Schedule: Heating Monday P1 Stop*, and enter a time.
3. The value is written at once and the block is read back, so the field shows what the controller
   took. The Monday sensor turns from `off` into `06:00-20:00` in the same moment.
4. Leave a period unused by giving its start and its stop the same non-midnight time, for example
   `06:00` twice.

#### Put the table on a dashboard

`dashboards/ecl310-weekly-program.yaml` is ready to paste: one card per weekday for heating, DHW and
the circulation pump P3, plus a section with buttons for the service described below. To build it
yourself, one card per day is enough - this is Monday:

```yaml
type: entities
title: Monday
entities:
  - entity: time.configuration_schedule_heating_monday_p1_start
    name: P1 start
  - entity: time.configuration_schedule_heating_monday_p1_stop
    name: P1 stop
  - entity: time.configuration_schedule_heating_monday_p2_start
    name: P2 start
  - entity: time.configuration_schedule_heating_monday_p2_stop
    name: P2 stop
  - entity: time.configuration_schedule_heating_monday_p3_start
    name: P3 start
  - entity: time.configuration_schedule_heating_monday_p3_stop
    name: P3 stop
```

#### What the controller means by a value

- **Unused period.** A period is unused when its start and stop are the same non-midnight time, for
  example `06:00` and `06:00`; the weekday sensor then reads `off`. A period the controller cleared
  is stored as `2400`/`2400` and also reads `off`.
- **Midnight.** `00:00` as a *stop* means 24:00. Therefore `00:00`/`00:00` written from Home
  Assistant is stored as `00:00`-`24:00`, not as an unused period: it runs all day. The day sensor
  shows `00:00-24:00`, while the stop time entity shows `00:00`. A period the controller cleared -
  it stores both boundaries as `2400` - starts at midnight as soon as you give it an end, so there
  is no need to correct the start first.
- **No overnight period.** A period cannot cross midnight, so a stop that comes before its start is
  refused with an error instead of being written for the controller to clamp. Split `22:00`-`06:00`
  into `22:00`-`00:00` and `00:00`-`06:00` on the day it ends.

#### Copy a whole week from a schedule helper

Home Assistant has a weekly editor of its own: the **Schedule** helper. The service
`danfoss_ecl310.import_weekly_program` copies a helper's timetable into one circuit, which is the
quickest way to fill 42 cells.

1. Create the helper under **Settings** > **Devices & Services** > **Helpers** > **Create helper** >
   **Schedule** and add the ranges you want.
2. Call the service once with `dry_run: true` to see the result, then without it.

```yaml
action: danfoss_ecl310.import_weekly_program
target:
  device_id: 1234abcd        # the ECL 310, needed when you have more than one
data:
  source: schedule.heating   # the Schedule helper
  circuit: 1                 # 1 = heating, 2 = DHW, 3 = circulation pump P3 (A247.1)
  dry_run: true              # answer with the plan, write nothing
```

In **Developer Tools** > **Actions** the same call is a form: pick the controller, pick the helper,
pick the circuit and tick *Dry run*. The response says what each weekday will hold, so the first call
already shows the finished table:

```json
{
  "circuit": 1,
  "dry_run": true,
  "registers_written": 0,
  "program": {
    "Monday": ["06:00-22:00", "off", "off"],
    "Tuesday": ["06:00-22:00", "off", "off"],
    "Wednesday": ["06:00-22:00", "off", "off"],
    "Thursday": ["06:00-22:00", "off", "off"],
    "Friday": ["06:00-22:00", "off", "off"],
    "Saturday": ["07:00-23:00", "off", "off"],
    "Sunday": ["07:00-23:00", "off", "off"]
  }
}
```

Without `dry_run` the service writes the plan and answers the same way, with `registers_written`
counting the registers it actually changed - a value the controller already holds is not written a
second time. The helper itself is only read, never written, so it stays the single place the
timetable is maintained. To keep the two in step, call the service from an automation:

```yaml
automation:
  - alias: Copy the heating plan into the ECL 310
    triggers:
      - trigger: time
        at: "03:00:00"
    actions:
      - action: danfoss_ecl310.import_weekly_program
        target:
          device_id: 1234abcd
        data:
          source: schedule.heating
          circuit: 1
```

The whole week is validated before the first register is written, so a refused plan leaves the
controller untouched:

| Situation | Result |
| --- | --- |
| Weekday with more than three ranges | Error, nothing is written. The controller holds three periods, and truncating would silently drop part of the plan. |
| Range that ends before it starts | Error, nothing is written. |
| Ranges that overlap | Written, with a warning in the log naming the day and both periods. |
| Weekday with fewer than three ranges | Written; the remaining periods are set to unused. |
| Helper with a day that has no range | Written; all three periods of that day are set to unused. |
| Entity that is not a schedule helper | Error naming the entity. |
| Circuit the application does not have | Error naming the circuit. |
| More than one controller and no device in the call | Error asking for one. |

If a register still fails while the plan is written, the import stops with an error and the table is
re-read, so it shows what the controller actually holds rather than what was intended.

### Device layout

The controller itself carries the identity and no entities. All entities are placed on child devices,
so related values are not all on one page.

| Device | Contents |
| --- | --- |
| **ECL 310** | The controller: manufacturer, model, serial number, firmware and hardware revision |
| **Controls** (A247.1) | Heating setpoints, heat curve, optimisation, pump protection and the heating switches |
| **DHW Circuit** (A247.1) | DHW setpoints, charging settings, valve loop, antibacterial function and the DHW switches |
| **Sensors** (A247.1) | Temperatures, modes, valve movement and limits |
| **Pumps** (A247.1) | Pumps P1 to P3 and their manual modes |
| **Master Circuit** (P330.7) | S3/S5, pump P1, valve M1 and the master limits |
| **Heating Circuit 1 / 2** (P330.7) | Flow and return sensors, pump, valve, mode select, setpoints, heat curve, limits and their weekly program (day sensors and 42 editable time cells) |
| **Meters** (P330.7) | M-Bus meters 1 and 2 |
| **Controls**, **Sensors**, **Pumps** (A230.1) | Setpoints and heat curve; temperatures, mode and valve M1; pump P1 and relay P2 |
| **Heating Schedule** (A247.1, A230.1) | The heating weekly program: 7 day sensors; on A247.1 also the 42 editable time cells |
| **DHW Schedule** (A247.1) | The DHW weekly program: 7 day sensors and 42 editable time cells |
| **Circulation Pump P3 Schedule** (A247.1) | The `Schedule circ. P` program of the DHW circulation pump P3: 7 day sensors and 42 editable time cells |
| **Relay P2 Schedule** (A230.1) | The read-only day sensors of the Relay P2 weekly program |
| **Polling Intervals** | The three polling interval sliders (status, temperature, settings) |
| **Configuration** | The controller-wide switches (broadcast setpoint, continue application, screed drying) and the power failure duration |
| **Diagnostics** | The alarm indicator, limits, setpoint read-backs and system information |

Disabling the controller disables its child devices with it.

The room setpoints for comfort and setback and the operating mode are the controls of a device. All
other numbers, the switches and the weekly-program times are listed under **Configuration** on the
device page. A sensor that only repeats a number, such as `Set: Comfort (Read)`, is disabled on a new
installation. Existing installations keep the
sensors they have.

Entity IDs and unique IDs are stored the first time an entity is registered, so existing installs
keep exactly the IDs they have. On a fresh install the device name becomes part of newly generated
entity IDs, for example `number.controls_set_target_comfort`, because Home Assistant prefixes the
device name for entities that use it. The weekly-program and polling entities are the exception:
their `configuration_...` entity IDs are kept explicitly on fresh installs as well (for example
`time.configuration_schedule_heating_monday_p1_start` and
`number.configuration_interval_status`), and their entity names and unique IDs are unchanged.

## How it works

The integration does not open a socket of its own. It asks Home Assistant's Modbus integration for a
unit on the controller (`async_get_unit`), so other Modbus integrations can share the same connection
and every request uses unit 254.

Three coordinators poll the controller at adjustable intervals and each poll batches neighbouring
registers into one Modbus request, up to 100 registers per block. A fourth, fixed-interval
coordinator reads the weekly program: it lives in a register block Danfoss describes in the menus
but not in the parameter list, so it is polled on its own and a controller that does not answer it
cannot affect any other entity. A fifth one reads the two alarm registers, separately for the same
reason.

| Coordinator | Default interval | Content |
| --- | --- | --- |
| Status | 30 s | Modes, pumps, valves and the setpoints that are tuned against the flow temperature |
| Temperature | 60 s | Sensor readings and temperature limits |
| Settings | 600 s | Static configuration, system information and the rarely changed settings |
| Alarms | 60 s | The alarm status, parameters 1024 and 1025 |
| Schedule | 900 s | The weekly program of A247.1 and P330.7, when the controller answers it |

The intervals can be changed at runtime through the `Interval: Status`, `Interval: Temperature` and
`Interval: Settings` number entities.

A block that fails only blanks its own registers. If nothing answers, the entities become unavailable
and are retried automatically on the next poll; the entry does not need to be reloaded. Since Home
Assistant 2026.12 an unreachable controller is logged once at info level when it becomes unavailable
and once when it recovers, instead of an error, so a controller that is switched off for the summer
does not fill the log. A register reference can span two consecutive registers, high word first,
which is used for the P330.7 meters and serial number.

All profiles follow the Danfoss addressing rule that a parameter ID *n* is served at the zero-based
register *n - 1*.

## Dashboards

The repository ships with ready-made Lovelace dashboards. They use built-in cards only; the only
additional card is [plotly-graph-card](https://github.com/dbuezas/lovelace-plotly-graph-card) for the
heating-curve graphs. A247.1 and P330.7 each have a dashboard and a weekly-program
table with their own entity ids. There is no ready-made dashboard for A230.1 yet.

| Dashboard | For | Files |
| --- | --- | --- |
| Standard dashboard | A247.1 | `dashboards/ecl310-dashboard.yaml`, helper `dashboards/ecl310-helpers.yaml` |
| Weekly program | A247.1 | `dashboards/ecl310-weekly-program.yaml` |
| Weekly program | P330.7 | `dashboards/p330-7/ecl310-p330-7-weekly-program.yaml` |
| P330.7 dashboard | P330.7 | `dashboards/p330-7/ecl310-p330-7-dashboard.yaml`, helpers `dashboards/p330-7/ecl310-p330-7-helpers.yaml` |

The standard dashboard has a standard view (temperatures, setpoints, operating states, history) and
an expert view (heating curve, limits, valves and pumps, diagnostics), switched by
`input_boolean.expert_mode`. The P330.7 dashboard has an **ECL 310** view with both heating circuits
and the meters and a **Hydraulik** view with a live hydraulic diagram.

Install steps are in [dashboards/README.md](dashboards/README.md) and
[dashboards/p330-7/README.md](dashboards/p330-7/README.md). An offline preview of the standard
dashboard with sample data is in [dashboards/preview/index.html](dashboards/preview/index.html).

## Register maps

The A247.1 register map lives in `const.py`; the application profiles, including P330.7 and A230.1, live in
`applications.py`. Both describe entities as dictionaries, so adding or changing a sensor needs no
change to the entity code:

```python
{
    "key": "unique_internal_key",   # Must be unique; part of the entity's unique ID
    "name": "Limit: Flow Max",      # English name; also names the entity ID
    "addr": 11200,                  # Modbus register address
    "type": "input",                # "input" or "holding"
    "signed": True,                 # Only for values that can be negative
    "scale": 0.01,                  # Multiplier, default 1
    "unit": UnitOfTemperature.CELSIUS,
    "device_class": SensorDeviceClass.TEMPERATURE,
    "precision": 1                  # Suggested decimals
}
```

Only registers that can genuinely hold a negative number should set `signed`. Temperatures do;
counters, status codes, serial numbers and firmware revisions do not, and marking one of them as
signed turns a serial number of 50000 into -15536.

The displayed name comes from the translation files. The key is derived from the English name -
`Limit: Flow Max` becomes `limit_flow_max` - so a new entity also needs an entry under
`entity.<platform>` in `strings.json` and in every file in `translations/`.
`tests/test_translations.py` reports a missing one.

Status registers can use a `trans_key` to show text instead of a number. The texts go into the
`state` block next to the name:

| Key | Values |
| --- | --- |
| `operating_mode` | 0 Standby, 1 Schedule, 2 Comfort, 3 Setback, 4 Frost protection, 5 Manual |
| `simple_on_off` | 0 Off, 1 On |
| `pump_mode` | 0 Auto, 1 Manual on, 2 Manual off |
| `valve_manual_mode` | 0 Auto, 1 Stop, 2 Closing, 3 Opening |

Danfoss addresses a parameter one register below its parameter number, which is why the demand offset
`12017` is read at register `12016`. The weekly program is the one exception that is not a parameter
at all: circuit `n` starts at parameter `3010 + 100 * n`, a weekday owns ten addresses of which the
first six hold three periods (start and stop each), and the four between two weekdays are not answered,
so a weekday is read as a block of its own.

A new application is added by writing a profile in `applications.py` and listing it in
`APPLICATIONS`; the setup form and the platforms read their entities from that profile.

Entities carry a `coordinator` key that names the group they are polled with, `status` (30 s) by
default and `settings` (600 s) for values that rarely change, and a `device_group` key that names the
child device they belong on.

## Troubleshooting

Enable debug logging in `configuration.yaml` to see what happens on the Modbus connection:

```yaml
logger:
  default: info
  logs:
    custom_components.danfoss_ecl310: debug
    modbus_connection: debug
    pymodbus: debug
```

To report a problem, attach the diagnostics file: **Settings** > **Devices & Services** > **Danfoss
ECL 310**, then **Download diagnostics** in the menu of the entry. It lists the raw value of every
register the integration reads. The IP address, the name and the serial number are left out.

- **Failed to connect during setup:** check the IP address and that port 502 is reachable. Make sure
  no other Modbus client holds the controller's single available session.
- **Entities unavailable:** the controller did not answer a poll, usually because it is busy or
  restarting. The integration reconnects by itself.
- **Entities on a different device than expected:** since 1.2.0 they are grouped across the
  controller and its child devices. Entity IDs do not change, so automations keep working.
- **System values missing after an upgrade from 1.1.x:** those sensors used to be registered as
  disabled. Existing entities keep the state they were created with, so enable them once under
  **Settings** > **Devices & Services** > **Entities**.
- **A setpoint has no effect at the top of its range:** the configured ranges are defaults for the
  application. Check the permitted range in the controller and adjust `min`/`max` in `const.py`
  (A247.1) or `applications.py` (P330.7 and A230.1).
- **The weekly-program cells and day sensors are always unavailable:** the controller is not
  answering the weekly-program block. It is not part of the documented parameter list, so it is read
  on its own and cannot affect any other entity. Check debug logging for the block that fails.
- **A weekly-program cell reports an unknown value:** that one register has not been read yet, which
  is what a failed block leaves behind. It fills in on the next poll; a change to such a cell is
  refused rather than guessed.
- **A time cannot be written:** the stop you entered comes before the start of the same period. A
  period cannot cross midnight - program `22:00`-`00:00` and `00:00`-`06:00` instead.
- **`import_weekly_program` refuses a weekday:** the Schedule helper holds more ranges on that day
  than the controller has periods (three). Merge or remove ranges in the helper.

## Translations

The integration is available in English (default), German, Spanish, French and Italian. This
includes the names of the entities and devices.

Dialogs, states and messages follow the language of the Home Assistant user profile. The names of
entities and devices follow the language of the Home Assistant system (*Settings > System > General*).

**Entity IDs stay English in every language**, so the dashboards in this repository and the examples
on this page work regardless of the language. An existing installation keeps the entity IDs it has,
and a name you gave an entity or a device yourself is never replaced.

To add a language, copy `translations/en.json` to `translations/<language>.json` and translate the
texts. A name that is missing in a language is shown in English.

## Project layout

| File | Responsibility |
| --- | --- |
| `__init__.py` | Entry setup, the five coordinators, the controller and its child devices |
| `device.py` | Register model, block planning, decoding and writes; no Home Assistant imports |
| `entity.py` | Shared entity base: translated name, English entity ID, device |
| `const.py` | The A247.1 register map, entity descriptions and polling intervals |
| `applications.py` | Application profiles (A247.1, P330.7, A230.1) and the P330.7 and A230.1 register maps |
| `sensor.py` | Sensor, valve movement and weekly program entities |
| `binary_sensor.py` | The alarm indicator |
| `number.py` | Writable setpoints and the polling interval entities |
| `switch.py` | Writable OFF/ON parameters |
| `time.py` | The weekly program as editable start and stop cells |
| `diagnostics.py` | The diagnostics download with the raw register values |
| `weekly.py` | HHMM conversion and the unused-period rules |
| `select.py` | Writable operating mode (P330.7) |
| `services.py` | `import_weekly_program`: copies a schedule helper into a circuit |
| `config_flow.py` | Setup and reconfigure flows, application check |
| `services.yaml` | Selectors for the service form |
| `strings.json`, `translations/` | UI strings and the five translations |
| `brand/` | The integration icon and logo |

## Support

Report bugs and feature requests on the
[issue tracker](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/issues). Include the
diagnostics file, or your Home Assistant and integration version, and relevant debug logs.

## Release notes

The current release is **1.8.2**, which adds an alarm indicator, the validation checks for the
Marketplace catalog and tests against a simulated controller.

- **Alarm indicator.** A binary sensor on the Diagnostics device shows whether the controller
  reports an alarm, for all three applications. Its `active_alarms` attribute lists the alarm
  numbers; what a number means depends on the application and is shown on the controller. Alarms
  are only read, never cleared.
- **Validation on GitHub.** hassfest and the HACS action run for every push and pull request and
  once a day, the two checks the Marketplace catalog requires.
- **Tests against a simulated controller.** They set the integration up inside Home Assistant and
  cover setup, outages, writing, the alarm indicator and the weekly program.
- **Controller as a field in the service form.** `import_weekly_program` offers the controller as a
  field instead of a target, as hassfest requires; calls with `target: device_id` keep working.
- **Address change confirmed.** Changing the address of a controller ended with the untranslated
  text `reconfigure_successful`; the text is now translated in all five languages.

The previous release, **1.8.1**, makes setup find the controller's application and reports
connection problems more clearly: setup reads the application from the controller (registers 2059
to 2062, for example `P330.7 V03`), asks for it only if the controller does not report one, names
an application without a profile, warns about a wrong application and explains connection errors.
**1.8.0** added translated entity and device names, a diagnostics download, controller recognition
by serial number and the GitHub test workflow. **1.7.0** split the overloaded
Configuration device into topic devices without renaming or renumbering any entity: the weekly
programs moved to **Heating Schedule**, **DHW Schedule** and **Circulation Pump P3 Schedule**, the
polling sliders to **Polling Intervals**, and the A230.1 day sensors to their own schedule devices.
**1.6.1** fixed unconnected temperature inputs showing 192.0 °C instead of unknown. **1.6.0** added
the weekly program of the A247.1 DHW circulation pump P3: circuit 3 in the parameter block 3310 ff.
(registers 3309-3374) with seven weekday sensors and 42 editable time entities named
`Schedule: Circulation Pump P3 ...`, accepted by `danfoss_ecl310.import_weekly_program` as
`circuit: 3`, and laid out in `dashboards/ecl310-weekly-program.yaml` as 126 editable time cells
across heating, DHW and P3.
**1.5.1** fixed the A247.1 return limit scaling and removed three unsupported entities (issue #13),
and bundled the P330.7 weekly-program dashboard from PR #14. **1.5.0** was the full release of the
1.4.0 series and the first stable release since 1.3.4: it completed the A247.1 register map, added
the switch platform, made the weekly program editable on A247.1 and on both heating circuits of
P330.7, and added the **A230.1** profile for a single weather-compensated heating circuit without
DHW.

The remaining entities keep their entity ids and unique ids. The complete history is in
[CHANGELOG.md](CHANGELOG.md); published releases are on the
[releases page](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/releases).

## License

This project is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE).

## Disclaimer

This project is not affiliated with, endorsed by or supported by Danfoss. "Danfoss" and "ECL" are
used only to identify the hardware this integration controls. All trademarks are the property of
their respective owners.
