# Danfoss ECL310 for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Maintainer](https://img.shields.io/badge/maintainer-acdcnow-blue)](https://github.com/acdcnow)
[![Version](https://img.shields.io/badge/version-1.3.3-green)]()

![Danfoss ECL 310](custom_components/danfoss_ecl310/brand/logo.png)

This is a custom integration for **Home Assistant** to monitor and control **Danfoss ECL310** district heating controllers via **Modbus TCP**.
Supported applications: **A247.1 (V01)** and **P330.7** (selected during setup, see [Applications](#-applications)).

It supports reading temperatures, pump/valve statuses, and operating modes, as well as writing target temperatures and the heat curve back to the controller.

## ⚠️ Requirements

* Home Assistant **2026.11.0** or newer.
* The built-in **Modbus** integration (installed automatically as a dependency). It does not need any YAML configuration of its own.

The controller is always addressed on Modbus unit **254**, which is fixed by Danfoss for the ECL 310 and therefore is not asked for during setup.

## 🧭 Applications

The ECL 310 runs one *application key* at a time, and which registers exist depends on it. The application is chosen when the entry is created:

| Application | What it is | Entities |
| --- | --- | --- |
| **A247.1** | One heating circuit and one DHW circuit | Unchanged. This is the default, so existing installs keep working without any action. |
| **P330.7** | A master circuit plus two heating circuits as sub-circuits, no DHW | Sensors S1, S3, S4, S5, S9 (S6/S7 optional and off by default), modes and pumps/valves, the limits and read-backs of both heating circuits and the master circuit, the heat curves and slopes, the M-Bus energy meters 1 and 2, and writable room setpoints (comfort and setback) and a writable operating mode for both heating circuits. |

During setup the controller's application key (register 2060) and subtype (register 2061) are read. If they contradict a P330.7 selection, setup is refused with *The controller runs a different application than the one selected*. The application cannot be changed on an existing entry: entities are tied to the register map they were created with, so add a new entry instead.

**P330.7 notes**

* **Devices by circuit.** The entities are grouped by circuit instead of by function: `Master Circuit` (sensors S3/S5, pump P1, valve M1, limits), `Heating Circuit 1` and `Heating Circuit 2` (flow and return sensors, pump, valve, operating mode, setpoints, heat curve, limits and the room setpoints you can change), `Meters`, `Sensors` (outdoor temperature and the optional ECA room unit), `Diagnostics` (system information) and `Configuration` (polling intervals). Entity names therefore carry no circuit number, e.g. `sensor.ecl_1_heating_circuit_1_temp_flow_s4`.
* The parameter blocks are `11xxx` (heating circuit 1), `12xxx` (heating circuit 2) and `15xxx` (master circuit), following the Danfoss P330 operating guide, section 7.8. A parameter ID *n* is served at the register *n - 1*; this was checked against the factory defaults of about 50 parameters on a P330.7.
* Sensors S4/S6 are shown for heating circuit 1 and S9/S7 for heating circuit 2, with pumps P2 and P3. This matches the flow targets, which sit about 2 K below S4 and S9, the application diagram of the controller (P330_7 ex. a) and the live data of the Leanheat Monitor. The return sensors S6/S7 are optional and disabled by default; enable them if they are connected. The ECA 32 room sensors S13 and S14 (registers 10218 and 10219, taken from Danfoss's communication description; the numbering "S(n) at 10199 + n" only holds up to S12) and the room temperature of an ECA30 room unit with address A (register 10212, `Temp: Room (ECA A)`) are optional and disabled by default. S13 and S14 were not connected on the test controller: both registers read 192.00 °C there, which the controller's interface shows as "--".
* P330.7 has three valves: M1 in the master circuit, M2 in circuit 1 and M3 in circuit 2 (application diagram on page 20 of the P330 operating guide; the Leanheat Monitor's own diagram leaves M2 out, but its manual output list, the flow temperature S4 and the status registers show that M2 is there). The manual modes of M2 and M3 are at registers 4061 and 4063 (A247.1: 4060 and 4061), taken from the manual output list of the controller's interface. The valve status registers 3999-4004 are the A247.1 ones: on a P330.7, 3999 pulsed while M1 opened, 4000 while it closed, and 4001 and 4003 pulsed as well. Which of 4001/4003 belongs to which valve follows the A247.1 layout (M2, M3) and has not been checked one valve at a time. The controller reports valve movement as pulses of about a second, so with the default polling interval the `Movement` sensors mostly show `stop`.
* Not confirmed on a P330.7: the meaning of registers 11500 / 12500 (shown as the circuit flow targets). The heat curve registers (11399-11404 and 12399-12404) have no entry in Danfoss's parameter table, but they match the curves shown in the controller's interface.
* Verified on a P330.7 with Home Assistant 2026.11.0: the entities are created and show the same values as the registers read directly from the controller (application key 330, subtype 7, setpoints, limits, heat curves, temperatures, meters).
* **Energy meters:** `Meter 1` and `Meter 2` (M-Bus, configured at parameters 6000 and 6050; meters 3-5 are not used) appear on their own `Meters` device. `Energy` (kWh, total increasing, so it works in the Energy dashboard), `Power` (kW), `Flow` (l/h), `Volume` (m³) and the supply and return temperatures are read per meter. Checked on a P330.7: all six values of both meters match the "Gerätezähler" page of the Leanheat Monitor, and the energy of both meters is identical to what an existing Modbus YAML configuration reads. The monitor shows further meter data (tariff energies, operating hours, the meter's serial number) that this profile does not read.
* **Serial number:** Danfoss's communication description lists "Serial high part" as parameter 36 and "Serial low part" as parameter 37, i.e. registers 35 and 36. On the test controller they read 4 and 61646, i.e. 323790, which is the number the controller's interface shows. The P330.7 profile reads both; the A247.1 profile still reads register 36 only and therefore shows 61646 on such a controller.
* **Source:** most register meanings above were checked against Danfoss's *ECL Comfort 210 / 296 / 310, communication description* (section 9.5, parameter list), in addition to the P330 operating guide and the test controller: valve outputs (triacs 1-6 are parameters 4000-4005, i.e. registers 3999-4004: M1 3999/4000, M2 4001/4002, M3 4003/4004), pumps (relays 1-6 from parameter 4006), the per-output override registers (4059-4064 for triacs, 4065-4070 for relays), application info (2060-2063), the M-Bus meter layout (meter 1 at 6000, meter 2 at 6050) and the sensor registers.
* The room setpoints (comfort and setback, 5...40 °C as in the controller's own interface) and the **operating mode** of each heating circuit are writable. The mode is a `select` entity (`Mode: Operating Mode (Select)`) with the options *Schedule*, *Comfort*, *Setback* and *Frost protection* (codes 1...4 of the Danfoss communication description, section 6.4); it writes the holding register at the address the mode sensor reads (4200 for circuit 1, 4201 for circuit 2). *Manual operation* is not offered because the controller applies it to every circuit at once. Everything else on P330.7 is read-only until writing it has been verified.
* The heat curve registers (11399-11404) hold the raw curve points. The controller's interface draws them clipped to the maximum flow temperature, so `-30°C` reads 90 while the interface shows 70. The heat curve slope (register 11174 / 12174, in tenths) is read as well; both match the interface (1.1 and 1.2). Circuit 2's curve starts at register 12399; its six points (85, 67, 55, 49, 43, 31) match the interface (parameters 12400-12405).
* Other P330 subtypes are not covered. Adding one means adding a profile in `applications.py`.

## 🚀 Version 1.3.3

1.3.3 corrects four sensor labels of the A247.1 profile. The register map, the setup and the P330.7 profile are unchanged. The full list is in [CHANGELOG.md](CHANGELOG.md).

**Fixed**

* **Sensor labels S2, S4, S5 and S6.** `Temp: Room (S2)` is the DHW return, `Temp: DHW (S4)` the DHW flow, `Temp: S5` the heating return and `Temp: S6` the upper DHW storage temperature. Only the names change: keys, unique ids, addresses and scaling stay, so existing entities keep their ids and history. Registers `11181`/`11182` and the range of `11179`/`11180` stay as they are until the conflicting reports in [#4](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/issues/4) and [#5](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/issues/5) are checked on a controller.

## 🚀 Version 1.3.2

1.3.2 adds a ready-made dashboard for the **P330.7** application. The integration itself is unchanged. The full
list is in [CHANGELOG.md](CHANGELOG.md).

**Added**

* **Dashboard for P330.7** in [`dashboards/p330-7/`](dashboards/p330-7/README.md): two views, **ECL 310**
  (master circuit, both heating circuits with history, meters; with the expert switch also heating
  curves as graphs, parameters and system information) and **Hydraulik** (live hydraulic diagram). It needs
  the Plotly Graph Card (HACS) and the helpers in `ecl310-p330-7-helpers.yaml`. The entity ids assume the
  device name `ECL 1`.

## 🚀 Version 1.3.1

1.3.1 gives the measured temperatures of the P330.7 profile long-term statistics. The full list is in
[CHANGELOG.md](CHANGELOG.md).

**Fixed**

* **P330.7 temperatures had no long-term statistics.** The measured temperatures (outdoor, flow, return,
  room sensors, flow targets and the meters' supply and return temperatures) now carry
  `state_class: measurement`, so Home Assistant keeps their mean, minimum and maximum over time. The
  statistics start when the update is installed. The read-back settings (limits, set values, curves) are
  not measurements and stay without. `A247.1` is unchanged.

## 🚀 Version 1.3.0

1.3.0 adds a second application, **P330.7**, and a selector for the application in the setup form.
Existing installs keep working unchanged: an entry without an application is A247.1. The full list is in
[CHANGELOG.md](CHANGELOG.md).

**Added**

* **Selectable application** (A247.1 or P330.7); the setup checks the application key and subtype the
  controller reports and refuses a mismatch.
* **P330.7 profile:** a master circuit with two heating circuits, grouped on `Master Circuit`,
  `Heating Circuit 1`, `Heating Circuit 2` and `Meters` devices, with the M-Bus energy meters, valve
  movement sensors and writable comfort and setback room setpoints.
* **Writable operating mode on P330.7:** a `select` entity per heating circuit with *Schedule*,
  *Comfort*, *Setback* and *Frost protection*. Manual operation is not offered because the controller
  applies it to every circuit at once.
* 32-bit register values and per-entity devices, which the P330.7 profile needs.

**Fixed**

* **The integration icon showed a clipped "D"** - it is now the complete letter.

## 🚀 Version 1.2.4

1.2.4 puts `Limit: Summer Cutout` back on the register that actually holds it. The full list is in
[CHANGELOG.md](CHANGELOG.md).

**Fixed**

* **`Limit: Summer Cutout` was showing the setback setpoint** - 1.2.3 moved the sensor to register
  **`11180`**, which is the *setback* setpoint (Danfoss parameter `11181`, tenths of a degree), so a
  `19.0 °C` setback appeared as `190`. The summer cut-out is parameter **`11179`**, and an ECL
  parameter *n* is served at the zero-based register *n - 1* on this controller, so the sensor reads
  **`11178`** again - still in whole degrees, `0` = OFF.

## 🚀 Version 1.2.3

1.2.3 fixes the scaling of one register and raises the minimum Home Assistant version to
**2026.11.0**. The full list is in [CHANGELOG.md](CHANGELOG.md).

**Fixed**

* **`Limit: Summer Cutout` was shown ten times too small** - a `20 °C` limit appeared as `2.0 °C`.
  The limit is a **whole-degree** value (`0...50`, `0` = OFF), not tenths, so it is no longer
  multiplied by `0.1`, and it now reads register **`11180`** instead of `11178`. It shows the same
  value as the controller's display.

**Changed**

* **Home Assistant 2026.11.0 or newer is required.** The setup uses the 2026.11 device registry and
  config entry APIs: `DeviceInfo` is a dataclass there, devices are registered through
  `async_get_or_create_from_info`, and unloading uses `async_unload_platforms_or_raise`.
* The integration now declares the manifest category **`climate.thermostats_heating`**.

## 🚀 Version 1.2.2

1.2.2 corrects two register addresses and adds the remaining application 247.1 values. The full list
is in [CHANGELOG.md](CHANGELOG.md) and in the [release notes](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/releases/tag/v1.2.2).

**Fixed**

* **`Limit: Summer Cutout`** was reading `11189`; the controller reports it on **`11178`**. It never
  answered, which is why the log filled with `summer_cutout` in the *"did not answer this cycle"*
  warning.
* **`Temp: Flow Target (Calc)`** was reading `11253`; the calculated flow target is on **`11252`**,
  which is why it appeared in the same warning.
* **Three temperatures were decoded with the wrong scale** (10-100x too large):
  **`Temp: Flow Target (Calc)`** showed `246.30` instead of `24.63`, and **`Temp: Outdoor (Acc.)`**
  / **`Temp: Reference Place`** showed `1619.0` / `2463.0` instead of `16.19` / `24.63`. They are
  hundredths-of-a-degree registers and now use `scale: 0.01`.

**Added**

* **`Temp: Outdoor (Acc.)`** (`11099`) and **`Temp: Reference Place`** (`11500`) on the **Sensors**
  device.
* **Pump protection and start temperatures** as both a read-only sensor *and* a writable number:
  **Pump Frost Protection** (`11076`), **Pump Start Temperature** (`11077`) and
  **Circ Pump Frost Protection** (`12075`). The numbers live on **Controls**, their read-backs on
  **Diagnostics**.

**Changed**

* **`Temp: Flow Target (Calc)`**, **`Temp: Outdoor (Acc.)`** and **`Temp: Reference Place`** now
  show **two decimal places**.
* The **brand images** are now the Danfoss logo - the light and dark wordmark plus the Danfoss "D"
  as the integration icon - replacing the previous custom artwork.

Both corrected sensors keep their entity IDs - only the register behind them changed - so nothing has
to be re-mapped after upgrading. The three temperatures above are hundredths-of-a-degree registers,
so they use `scale: 0.01` and are shown with two decimals.

## 🚀 Version 1.2.0

1.2.0 replaces the integration's own Modbus socket with Home Assistant's built-in **Modbus**
integration. That is what makes it work on 2026.9+, lets other Modbus clients share the
controller, and removes the pymodbus version juggling of 1.1.x. The full list is in
[CHANGELOG.md](CHANGELOG.md) and in the [release notes](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/releases/tag/v1.2.0).

> **⚠️ Home Assistant 2026.9 or newer is required.** On an older Home Assistant the integration will not load at all.

**What changed since 1.1.9**

| | |
| --- | --- |
| **Shared connection** | The controller is read through the Modbus integration (`async_get_unit`), so a second Modbus client on the same controller no longer competes for the one available session. |
| **Five devices** | Entities are grouped onto **Controls**, **Sensors**, **Pumps**, **Configuration** and **Diagnostics** ([see below](#-devices)) instead of piling up on one page. |
| **Batched polling** | Neighbouring registers are read as one Modbus block per group; the three intervals (status 30 s, temperature 60 s, settings 600 s) are adjustable at runtime. |
| **Identity on the device page** | Serial number, firmware and hardware revision now reach the device registry - in 1.1.x the sensors holding them were registered as disabled and never ran. |
| **Honest errors** | A rejected write raises a visible error instead of failing silently, and a controller that stops answering marks its entities unavailable. |
| **Reconfigure** | The IP address can be changed from the integration's ⋮ menu without deleting and re-adding the entry. |
| **Dashboard included** | A ready-to-use Lovelace dashboard ships in [`dashboards/`](dashboards) ([see below](#-dashboard)). |

**Upgrading from 1.1.x is safe.** Entity IDs and unique IDs are stored the first time an entity is
registered, so an existing install keeps exactly the IDs it has - only the device page an entity is
filed under changes. Rolling back is equally safe: redownload **1.1.9** in HACS (or put the previous
folder back) and restart Home Assistant.

### What is worth checking

* The entities are now grouped onto several devices — **Controls**, **Sensors**, **Pumps**, **Configuration** and **Diagnostics**, all hanging off the controller device. Check that each one lands where you would expect.
* The controller's device page now shows a **serial number, firmware and hardware revision**. These never appeared in 1.1.9, because the sensors that held them were registered as disabled and so never ran.
* **Temperatures, pump and valve states** read the same as before, but they are now explicitly requested from unit 254 rather than relying on a Modbus keyword that recent versions of the underlying library had removed.
* Changing **Set: Target Comfort** / **Set: Target Setback** reaches the controller, and a rejected write now raises a visible error instead of failing silently.
* If you run another Modbus integration against the same controller, both should keep working — they now share a single connection instead of competing for it.
* **Reconfigure** on the integration's ⋮ menu lets you change the controller's IP without deleting and re-adding the entry.

Please report anything that looks wrong on the [issue tracker](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/issues), with debug logging enabled (see [Troubleshooting](#-troubleshooting)).

## ✨ Features

* **Shared Modbus connection:** The integration asks Home Assistant's Modbus integration for a unit on your controller instead of opening its own socket, so it never competes with other Modbus integrations for the device.
* **Multi-Device Support:** Add multiple ECL310 controllers by IP address; they will appear as separate devices in Home Assistant.
* **Setpoint Control:** Adjust "Comfort" and "Setback" target temperatures and the heating curve directly from the Lovelace UI. Changes are written back to the controller, and the controller's own response is reported if a write fails.
* **Localized:** Fully translated into **English, German, French, Italian, and Spanish**.
* **Robust Connection:** Dropped links are re-established automatically, and a controller that stops answering marks its entities unavailable instead of silently reporting no value.
* **Grouped Entities:** Sensors are logically named and grouped (e.g., "Mode: Pump P1", "Temp: Outdoor (S1)") for easy sorting.

## ⚙️ How it Works

The integration reads the controller through the Home Assistant **Modbus** integration, which owns the TCP connection. Three data coordinators poll the device at different intervals, and each poll batches neighbouring registers into a single Modbus request to keep the traffic on the bus low:

1. **Status (30s):** Pumps, valves, operating modes and the writable setpoints.
2. **Temperature (60s):** Sensor readings and temperature limits.
3. **Settings (600s):** Static configuration and system information.

Every interval is adjustable at runtime through the *Interval:* number entities.

**Note:** Setpoints are polled on the fastest interval. When you change a value in Home Assistant it is written to the Modbus register immediately and shown right away; the next poll confirms what the controller accepted.

## 🧩 Devices

The integration creates a device for the controller itself and a **child device per group**, so related entities are not all jumbled onto one page:

| Device | What is on it |
| --- | --- |
| **ECL 310** *(the controller)* | The identity only — manufacturer, model, serial number, firmware and hardware revision. No entities of its own. |
| **Controls** | The writable values: comfort and setback setpoints, heat curve slope, the six curve coordinates, and the pump protection and start temperatures. |
| **Sensors** | The live readings: temperatures, operating modes, valve travel, the accumulated outdoor and reference temperatures, and the return and summer limits. |
| **Pumps** | The three circulation pumps and their manual modes. |
| **Configuration** | The polling interval sliders. |
| **Diagnostics** | Limits, setpoint read-backs and system information — hidden from the main view by their entity category. |

The group devices are [child devices](https://developers.home-assistant.io/blog/2026/08/19/device-registry-websocket-api-changes) of the controller, so they nest underneath it rather than appearing as unrelated entries. Disabling the controller disables its children along with it.

**Upgrading changes nothing about your entities.** Entity IDs and unique IDs are stored the first time an entity is registered, so existing installs keep exactly the IDs they have. On a *fresh* install the group device's name becomes part of any newly generated entity ID — for example `number.controls_set_target_comfort` — because Home Assistant prefixes the device name for entities that use it.

The grouping itself lives in `const.py`: `device_group_for_sensor()` decides between Sensors, Pumps and Diagnostics, `NUMBER_ENTITIES` go to Controls and `INTERVAL_ENTITIES` to Configuration.

---

## 📥 Installation

### Option 1: HACS (Recommended)

1. Open HACS in Home Assistant.
2. Go to "Integrations" > Top right menu > "Custom repositories".
3. Enter the URL of this GitHub repository.
4. Category: **Integration**.
5. Click **Add** and then install "Danfoss ECL310".
6. Restart Home Assistant.

### Option 2: Manual Installation

1. Download the `danfoss_ecl310` folder from this repository.
2. Copy the folder into your Home Assistant `config/custom_components/` directory.
3. The path should look like this: `/config/custom_components/danfoss_ecl310/__init__.py`.
4. Restart Home Assistant.

---

## 🚀 Configuration

1. Go to **Settings** -> **Devices & Services**.
2. Click **Add Integration** in the bottom right.
3. Search for **Danfoss ECL310**.
4. Enter the **IP Address** of your controller.
5. Enter the **Port** (Default is `502`).
6. Select the **Application** that is loaded on your controller (default `A247.1`).
7. Click Submit.

The connection is verified before the entry is created, so a wrong IP is reported as *Failed to connect* rather than creating a broken device.

*To add a second device, simply repeat these steps with a different IP address. To point an existing entry at a new address, use the **Reconfigure** option on the integration's menu — there is no need to delete and re-add it.*

---

## 📊 Dashboard

A ready-to-use Lovelace dashboard is included, built for the **sections** view:

* **Standard view** (`input_boolean.expert_mode = off`): the live temperatures as tiles with bar gauges, the setpoint sliders, a storage gauge, the operating states and a 72 h history.
* **Expert view** (`input_boolean.expert_mode = on`): everything above **plus** the heating curve with the current operating point, all curve setpoints, the limits, valves/pumps and the maintenance/diagnostics section.

**Standard view**

![Standard view](dashboards/preview/screenshot-standard.jpg)

**Expert view** - the three sections the view switch reveals

![Expert view](dashboards/preview/screenshot-expert.jpg)

The dashboard uses **built-in Home Assistant cards only** - no `card-mod`, no extra theme, no custom
CSS - and every value it shows comes from registers this integration already reads. It needs **no
template sensors**, so a missing helper cannot leave you with empty cards: the single helper it
requires is the view switch. The only HACS requirement is
[plotly-graph-card](https://github.com/dbuezas/lovelace-plotly-graph-card) for the heating curve.

Two files are involved:

| File | What it is |
| --- | --- |
| `dashboards/ecl310-helpers.yaml` | The **one** helper the dashboard needs: `input_boolean.expert_mode`, the switch between the two views. No integration can create an `input_boolean`, and Lovelace cannot switch a view on something it cannot see. Install it as a package. |
| `dashboards/ecl310-dashboard.yaml` | The dashboard itself. |

For **application P330.7** there is a separate dashboard with heating-curve graphs and a live hydraulic diagram: [`dashboards/p330-7/`](dashboards/p330-7/README.md).

**[→ Dashboard install guide](dashboards/README.md)** (3 steps: match the entity ids, install `dashboards/ecl310-helpers.yaml` as a package, paste `dashboards/ecl310-dashboard.yaml` into a dashboard).

Want to look first? Open [`dashboards/preview/index.html`](dashboards/preview/index.html) in a browser - an offline preview with sample data, a working Standard/Expert switch and scenarios for the conditional warning cards.

---

## 🛠️ Advanced: Adjusting Sensors (`const.py`)

This integration is designed to be easily extensible. The A247.1 register mappings are defined in `const.py`, and the P330.7 profile in `applications.py`, which also collects the profiles. You do not need to touch the complex logic code to add a new sensor. The steps below describe A247.1.

### How to add or modify a sensor:

1. Open `custom_components/danfoss_ecl310/const.py`.
2. Locate the appropriate list based on how often you want the data to update:
   * `SENSORS_STATUS`: Status/Modes (default 30s).
   * `SENSORS_TEMPERATURE`: Temperatures (default 60s).
   * `SENSORS_SETTINGS`: Static settings and system info (default 600s).
3. Add a new line to the list dictionary.
4. **Restart Home Assistant.**

### Sensor Configuration Structure

```python
{
    "key": "unique_internal_key",   # Must be unique per device (e.g., "return_temp")
    "name": "Displayed Name",       # e.g., "Temp: Return"
    "addr": 12345,                  # The Modbus Register Address
    "type": "input",                # "input" (Input Register) or "holding" (Holding Register)
    "signed": True,                 # Optional: decode as a negative-capable int16. Default False.
    "scale": 0.01,                  # Optional: multiplier (e.g. 0.01 turns 2350 into 23.50). Default 1.
    "unit": UnitOfTemperature.CELSIUS,        # Optional: Unit
    "device_class": SensorDeviceClass.TEMPERATURE,  # Optional: Device class
    "icon": "mdi:thermometer",      # Optional: Icon
    "entity_category": EntityCategory.DIAGNOSTIC,   # Optional: "Diagnostic"/"Config" grouping
    "precision": 1,                 # Optional: suggested number of decimals
    "trans_key": "simple_on_off"    # Optional: Translation key for state mapping
}
```

> **`signed` matters.** Only registers that can genuinely hold a negative number should set it. Temperatures do; counters, status codes, serial numbers and firmware revisions do not, and marking one of those as signed turns e.g. a serial number of `50000` into `-15536`.

### Example: Adding a new Temperature Sensor

If you want to read a temperature from register `11200`:

1. Go to `SENSORS_TEMPERATURE` in `const.py`.
2. Add this line:
```python
{"key": "my_new_temp", "name": "Temp: New", "addr": 11200, "type": "input", "signed": True, "scale": 0.01, "unit": UnitOfTemperature.CELSIUS, "device_class": SensorDeviceClass.TEMPERATURE},
```
3. **Restart Home Assistant.**

### Available Translation Keys

If you are reading a status register (0/1), you can use these keys in `trans_key` to make the UI show text instead of numbers:

* `operating_mode`: 0 = Standby, 1 = Schedule, 2 = Comfort, 3 = Setback, 4 = Frost Protection, 5 = Manual
* `simple_on_off`: 0 = Off, 1 = On (Localized)
* `pump_mode`: 0 = Auto, 1 = Off, 2 = On
* `valve_manual_mode`: 0 = Auto, 1 = Stop, 2 = Closing, 3 = Opening

---

## 🐛 Troubleshooting

If values are not appearing or the connection fails, enable debug logging to see exactly what is happening on the Modbus connection.

Add this to your `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.danfoss_ecl310: debug
    modbus_connection: debug
    pymodbus: debug
```

**Common Issues:**

* **"Failed to connect" during setup:** Check that the IP is correct and that port 502 is reachable. Make sure no other Modbus client is holding the controller's single available session.
* **Entities unavailable:** The controller did not answer a poll — usually because it is busy or restarting. The integration reconnects by itself; there is no need to reload the integration.
* **The controller's entities sit on a different device than before:** Since 1.2.0 they are grouped across the controller plus **Controls**, **Sensors**, **Pumps**, **Configuration** and **Diagnostics**. Entity IDs do not change, so automations keep working — only the device page an entity is filed under differs.
* **Values still show as "Unknown" after upgrading from 1.1.x:** The *System:* sensors used to be registered as disabled. Entities that already exist keep the state they were created with, so enable them once under **Settings → Devices & Services → Entities** if you want to see them.
* **Setting the comfort temperature has no effect at the top of the range:** The setpoint range defaults to 10–90 °C. Verify the permitted range for your application in the controller and adjust `min`/`max` in `const.py` if it differs.

---

## 🌍 Translations

The integration is currently translated into:

* us English (Default)
* 🇩🇪 German
* 🇫🇷 French
* 🇮🇹 Italian
* 🇪🇸 Spanish

The language is automatically selected based on your Home Assistant user profile settings.

---

## 🧩 Project layout

| File | Responsibility |
| --- | --- |
| `__init__.py` | Entry setup, the three coordinators, and the controller and group devices. |
| `device.py` | Everything that knows the controller's registers. No Home Assistant imports, so it is testable against a mock bus. |
| `const.py` | The declarative A247.1 register and entity map, including which device each entity belongs on. |
| `applications.py` | The application profiles (A247.1, P330.7): which entities each application exposes. |
| `sensor.py` / `number.py` | The entities. |
| `config_flow.py` | Setup and reconfigure flows. |
| `brand/` | The integration's own icon and logo. Home Assistant reads these directly, so no entry in the brands repository is needed. |
| `info.md` | The short summary HACS can show instead of this README. |

> **`info.md` versus this README.** HACS only renders `info.md` when `render_readme` is `false` in `hacs.json`. This repository currently sets `render_readme: true`, so HACS shows this README and `info.md` stays unused — flip that flag to `false` if you would rather HACS show the shorter summary.
