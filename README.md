# Danfoss ECL 310 for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=acdcnow&repository=Danfoss-ECL-310-for-Home-Assistant&category=integration)
[![Maintainer](https://img.shields.io/badge/maintainer-acdcnow-blue)](https://github.com/acdcnow)
[![Version](https://img.shields.io/badge/version-1.3.4-green)]()
<!-- ha-marketplace:exclude-end -->

![Danfoss ECL 310](custom_components/danfoss_ecl310/brand/logo.png)

Custom integration for Home Assistant that monitors and controls a Danfoss ECL Comfort 310 district
heating controller over Modbus TCP. Two applications are supported, **A247.1** (default) and
**P330.7**, selected when the integration is added.

## Requirements

- Home Assistant 2026.11.0 or newer, including 2026.12.
- The built-in **Modbus** integration. It is installed automatically as a dependency and needs no
  YAML configuration of its own.
- Network access to the controller, on port 502 by default.

The controller is always addressed on Modbus unit 254, which Danfoss fixes for the ECL 310, so the
unit is not part of the setup form.

## Applications

| Application | Circuits | Entities |
| --- | --- | --- |
| **A247.1** | One heating circuit and one DHW circuit | 46 sensors, 3 valve movement sensors, 12 number entities, 3 polling interval entities |
| **P330.7** | A master circuit with two heating circuits, no DHW | 91 sensors, 3 valve movement sensors, 4 number entities, 2 select entities, 3 polling interval entities |

A247.1 is the default. An entry created before the application became selectable carries no
application value and is treated as A247.1, so existing installs need no migration and keep their
entity IDs.

When P330.7 is selected, setup reads the application key (register 2060) and the subtype (register
2061) and refuses a controller that reports different values. The application is fixed for the life
of an entry, because the entities are created from its register map: reconfigure changes the address
only, and refuses a controller that runs another application.

Application notes:

- P330.7 was verified on one controller with firmware 2.04 and application version 3. Other P330
  subtypes are not covered; adding one means adding a profile in `applications.py`.
- The optional P330.7 room sensors S13/S14 and the ECA 30 room unit are disabled by default. An
  unconnected sensor reads about 192 °C, which the controller's own display shows as `--`.
- Valve movement is reported by the controller as pulses of about a second, so at the default polling
  interval the movement sensors mostly read `stop`. This applies to both applications.
- On A247.1 the meaning of registers `11181`/`11182` and the writable range of `11179`/`11180` are
  still open; see issues #4 and #5.

## Functions

### Readings

- **Temperatures.** A247.1 reads outdoor S1, DHW return S2, flow S3, DHW flow S4, heating return S5,
  upper DHW storage S6, the calculated flow target, the accumulated outdoor temperature and the
  reference place. P330.7 reads outdoor S1, master flow and return S3/S5, circuit 1 flow and return
  S4/S6, circuit 2 flow and return S9/S7, both flow targets, the accumulated outdoor temperature and
  the optional room sensors.
- **Operating modes** of the heating and DHW circuits. On P330.7 each heating circuit has its own
  mode sensor.
- **Pumps and valves.** Pumps P1 to P3, valve outputs M1 to M3, the manual override registers, and a
  derived movement sensor per valve (`opening`, `closing`, `stop`).
- **Limits and settings.** Flow minimum and maximum, summer cut-out, frost protection, return limits
  (A247.1), room and return influence (P330.7), and the read-back of every writable setpoint.
- **Heat curve.** The six curve points and the slope, for A247.1 and for both P330.7 heating
  circuits.
- **System information.** Serial number, firmware, hardware revision, Modbus address and application
  key. P330.7 also reads the application subtype and version, and the serial number as a full 32-bit
  value.
- **M-Bus meters (P330.7).** Energy, power, flow, volume and supply/return temperature for meters 1
  and 2. The energy sensors use `total_increasing`, so they can be used in the Energy dashboard.

### Writable values

| Value | A247.1 | P330.7 |
| --- | --- | --- |
| Comfort and setback setpoints | Yes, 10-90 °C | Yes, 5-40 °C |
| Heat curve slope and six points | Yes | Read-only |
| Pump frost protection and start temperature | Yes | Read-only |
| Circulation pump frost protection | Yes | - |
| Operating mode per circuit | Read-only sensor | Select: Schedule, Comfort, Setback, Frost protection |

Writes go to the holding register behind the entity. A rejected write raises an error in Home
Assistant, and the new value is shown immediately and confirmed by the next poll.

### Setup

- Setup through the Home Assistant UI: IP address, port (default 502), application and name. The
  connection is probed before the entry is created.
- Reconfigure changes the IP address and port without deleting and re-adding the entry.
- Several controllers can be added; each appears as its own device.

## How it works

The integration does not open a socket of its own. It asks Home Assistant's Modbus integration for a
unit on the controller (`async_get_unit`), so other Modbus integrations can share the same connection
and every request uses unit 254.

Three coordinators poll the controller at different intervals and each poll batches neighbouring
registers into one Modbus request, up to 100 registers per block:

| Coordinator | Default interval | Content |
| --- | --- | --- |
| Status | 30 s | Modes, pumps, valves and the writable setpoints |
| Temperature | 60 s | Sensor readings and temperature limits |
| Settings | 600 s | Static configuration and system information |

The intervals can be changed at runtime through the `Interval: Status`, `Interval: Temperature` and
`Interval: Settings` number entities.

A block that fails only blanks its own registers. If nothing answers, the entities become unavailable
and are retried automatically on the next poll; the entry does not need to be reloaded. Since Home
Assistant 2026.12 that is logged as a single info line per poll instead of an error with a traceback,
so a controller that is switched off for the summer does not fill the log. A register reference can
span two consecutive registers, high word first, which is used for the P330.7 meters and serial
number.

Both profiles follow the Danfoss addressing rule that a parameter ID *n* is served at the zero-based
register *n - 1*.

## Devices

The controller itself carries the identity and no entities. All entities are placed on child devices,
so related values are not all on one page.

| Device | Contents |
| --- | --- |
| **ECL 310** | The controller: manufacturer, model, serial number, firmware and hardware revision |
| **Controls** (A247.1) | Setpoints, heat curve and pump temperatures |
| **Sensors** (A247.1) | Temperatures, modes, valve movement and limits |
| **Pumps** (A247.1) | Pumps P1 to P3 and their manual modes |
| **Master Circuit** (P330.7) | S3/S5, pump P1, valve M1 and the master limits |
| **Heating Circuit 1 / 2** (P330.7) | Flow and return sensors, pump, valve, mode select, setpoints, heat curve and limits |
| **Meters** (P330.7) | M-Bus meters 1 and 2 |
| **Configuration** | The polling interval entities |
| **Diagnostics** | Limits, setpoint read-backs and system information |

Disabling the controller disables its child devices with it.

Entity IDs and unique IDs are stored the first time an entity is registered, so existing installs
keep exactly the IDs they have. On a fresh install the device name becomes part of newly generated
entity IDs, for example `number.controls_set_target_comfort`, because Home Assistant prefixes the
device name for entities that use it.

## Installation

<!-- ha-marketplace:exclude-start -->

### Marketplace

1. Open the Marketplace in Home Assistant.
2. Search for **Danfoss ECL 310**. While the repository is not in the catalog yet, use the badge above
   to open it in the Marketplace and add it as a custom repository.
3. Install the integration and restart Home Assistant when asked.

The Marketplace is built into Home Assistant since 2026.11. Before that, the same repository was
installed through HACS.

### Manual

1. Download the `custom_components/danfoss_ecl310` folder from this repository.
2. Copy it into your Home Assistant `config/custom_components/` directory.
3. Restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

## Configuration

1. Go to **Settings** > **Devices & Services**.
2. Choose **Add integration** and search for **Danfoss ECL 310**.
3. Enter the IP address and port of the controller.
4. Select the application loaded on the controller (default A247.1).
5. Optionally change the name, then submit.

The connection is verified before the entry is created, so a wrong address is reported as
*Failed to connect* instead of creating a broken device. To point an existing entry at a new address,
use **Reconfigure** on the integration's menu.

## Dashboards

Two ready-made Lovelace dashboards ship with the repository. Both use built-in cards only; the only
additional card is [plotly-graph-card](https://github.com/dbuezas/lovelace-plotly-graph-card) for the
heating-curve graphs.

| Dashboard | For | Files |
| --- | --- | --- |
| Standard dashboard | A247.1 | `dashboards/ecl310-dashboard.yaml`, helper `dashboards/ecl310-helpers.yaml` |
| P330.7 dashboard | P330.7 | `dashboards/p330-7/ecl310-p330-7-dashboard.yaml`, helpers `dashboards/p330-7/ecl310-p330-7-helpers.yaml` |

The standard dashboard has a standard view (temperatures, setpoints, operating states, history) and
an expert view (heating curve, limits, valves and pumps, diagnostics), switched by
`input_boolean.expert_mode`. The P330.7 dashboard has an **ECL 310** view with both heating circuits
and the meters and a **Hydraulik** view with a live hydraulic diagram.

Install steps are in [dashboards/README.md](dashboards/README.md) and
[dashboards/p330-7/README.md](dashboards/p330-7/README.md). An offline preview of the standard
dashboard with sample data is in [dashboards/preview/index.html](dashboards/preview/index.html).

## Register maps

The A247.1 register map lives in `const.py`; the application profiles, including P330.7, live in
`applications.py`. Both describe entities as dictionaries, so adding or changing a sensor needs no
change to the entity code:

```python
{
    "key": "unique_internal_key",   # Must be unique; part of the entity's unique ID
    "name": "Displayed Name",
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

Status registers can use a `trans_key` to show text instead of a number:

| Key | Values |
| --- | --- |
| `operating_mode` | 0 Standby, 1 Schedule, 2 Comfort, 3 Setback, 4 Frost protection, 5 Manual |
| `simple_on_off` | 0 Off, 1 On |
| `pump_mode` | 0 Auto, 1 Manual on, 2 Manual off |
| `valve_manual_mode` | 0 Auto, 1 Stop, 2 Closing, 3 Opening |

A new application is added by writing a profile in `applications.py` and listing it in
`APPLICATIONS`; the setup form and the platforms read their entities from that profile.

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
  (A247.1) or `applications.py` (P330.7).

## Translations

The integration is available in English (default), German, Spanish, French and Italian. The language
follows the Home Assistant user profile.

## Project layout

| File | Responsibility |
| --- | --- |
| `__init__.py` | Entry setup, the three coordinators, the controller and its child devices |
| `device.py` | Register model, block planning, decoding and writes; no Home Assistant imports |
| `const.py` | The A247.1 register map, entity descriptions and polling intervals |
| `applications.py` | Application profiles (A247.1, P330.7) and the P330.7 register map |
| `sensor.py` | Sensor and valve movement entities |
| `number.py` | Writable setpoints and the polling interval entities |
| `select.py` | Writable operating mode (P330.7) |
| `config_flow.py` | Setup and reconfigure flows, application check |
| `strings.json`, `translations/` | UI strings and the five translations |
| `brand/` | The integration icon and logo |

## Release history

### 1.3.4 (2026-12-04)

- Compatible with Home Assistant 2026.12. An unreachable controller is now reported through
  `UpdateFailedUnreachable` and logged as one info line instead of an error with a traceback; on
  2026.11 the import falls back to `UpdateFailed`, so the minimum version is unchanged.
- The manifest declares `connectivity: ["modbus"]` for the Marketplace connectivity filter, and the
  badges and installation steps are marked to stay out of the Marketplace page.
- No entity, unique ID or register change.

<details>
<summary>Older releases (1.2.0 - 1.3.3)</summary>

#### 1.3.3 (2026-12-04)

- A247.1: corrected the sensor labels of S2 (DHW return), S4 (DHW flow), S5 (heating return) and S6
  (upper DHW storage). Names only; keys, unique IDs, addresses and scaling are unchanged.

#### 1.3.2 (2026-11-24)

- Added a dashboard for P330.7 with two views and a live hydraulic diagram.

#### 1.3.1 (2026-11-16)

- P330.7 temperatures now provide long-term statistics (`state_class: measurement`).

#### 1.3.0 (2026-11-16)

- Added application selection and the P330.7 profile, a writable operating mode per heating circuit,
  32-bit register values and per-circuit devices. Existing A247.1 entries need no migration.
- Fixed the integration icon showing a clipped "D".

#### 1.2.4 (2026-11-07)

- `Limit: Summer Cutout` reads register `11178` again and uses whole degrees.

#### 1.2.3 (2026-11-07)

- Corrected the scale of `Limit: Summer Cutout`.
- Requires Home Assistant 2026.11.0 and uses its config entry and device registry APIs.

#### 1.2.2 (2026-10-09)

- Corrected two register addresses and the scale of three temperatures.
- Added the accumulated outdoor and reference temperatures and the pump protection and start values
  as sensors and numbers.
- Replaced the brand images with the Danfoss logo.

#### 1.2.1 (2026-09-29)

- The dashboard no longer depends on template sensors.

#### 1.2.0 (2026-09-29)

- Rewrote the transport to use Home Assistant's Modbus integration, with batched block reads.
- Added the dashboard, the device grouping, reconfigure and the controller identity on the device
  page.

</details>

The complete changelog is in [CHANGELOG.md](CHANGELOG.md), and the releases are on the
[releases page](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/releases).