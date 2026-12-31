# Danfoss ECL 310

Monitor and control a **Danfoss ECL 310** district heating controller over **Modbus TCP**, with the
applications **A247.1** (default), **P330.7** and **A230.1**.

Reads temperatures, pump and valve states and operating modes, and writes the heating curve and
setpoints back to the controller.

> **Requires Home Assistant 2026.11.0 or newer**, and the built-in **Modbus** integration. The
> controller is always addressed on Modbus unit 254, which is fixed by Danfoss and needs no
> configuration.

## At a glance

- **Shared Modbus connection.** The controller is read through Home Assistant's own Modbus
  integration, so this integration never opens a competing socket and other Modbus integrations can
  talk to the same controller.
- **Entities on child devices.** The controller itself carries the identity; Controls, DHW Circuit,
  Sensors, Pumps, the schedule devices (Heating Schedule, DHW Schedule, Circulation Pump P3
  Schedule), Polling Intervals, Configuration and Diagnostics each hold their own values, so
  entities are not all piled onto one page. P330.7 entries get a device per circuit and one for the
  M-Bus meters; A230.1 entries use Controls, Sensors, Pumps, Heating Schedule, Relay P2 Schedule,
  Polling Intervals, Configuration and Diagnostics. Moving the schedule and polling entities to
  their own devices does not rename them or change their entity IDs.
- **Setpoint control** for comfort and setback temperatures, the heat curve and, on A247.1, the
  optimisation, the pump and valve protection, the return temperature limit, the demand offsets, the
  frost protection, the DHW charging settings and valve loop, the summer/winter changeover and the DHW
  antibacterial function, written straight to the controller.
- **A230.1 profile** for a single weather-compensated heating circuit without DHW: the room setpoints
  and the heat curve are writable, everything else, including the weekly programs, is read-only.
- **Switches** for the twelve A247.1 parameters the controller stores as OFF or ON, such as the
  blocking protection, the optimised stop and the circulation control.
- **Weekly program** on A247.1 and P330.7: on A247.1 heating, DHW and the DHW circulation pump P3,
  and on P330.7 both heating circuits. One sensor per weekday and circuit shows the programmed
  comfort periods (`06:00-20:00`), and 42 time entities per circuit make the three comfort periods
  editable cell by cell. The service `danfoss_ecl310.import_weekly_program` copies the timetable of a
  Home Assistant Schedule helper into a circuit in one step. On A230.1 the programs are read-only
  and shown by the day sensors only.
- **Clear error reporting.** A rejected write raises a visible error, and a controller that stops
  answering marks its entities unavailable and logs one info line instead of an error.
- **Localized** into English, German, French, Italian and Spanish.
- **Brand images shipped with the integration**, so no entry in the brands repository is needed.

## Installation

### Marketplace

Open the Marketplace in Home Assistant, search for **Danfoss ECL 310** and install it. While the
repository is not in the catalog, add it as a custom repository from its link in the Marketplace.
Restart Home Assistant when asked.

### Manual

Copy `custom_components/danfoss_ecl310/` into your Home Assistant `config/custom_components/`
directory and restart.

## Configuration

**Settings** > **Devices & Services** > **Add integration** > **Danfoss ECL 310**, then enter the
controller's IP address and port (default `502`). The connection is verified before the entry is
created, so a wrong address is reported rather than leaving you with a dead device.

Add a second controller by repeating this with a different IP address. To move an existing entry to
a new address, use **Reconfigure** on the integration's menu; there is no need to delete and
re-add it.

## Compatibility

Requires **Home Assistant 2026.11.0 or newer** and supports **2026.12**, where an unreachable
controller is reported through `UpdateFailedUnreachable`. See the
[releases page](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/releases) for the
changelog.

## Full documentation

The [README](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant#readme) covers the
device layout, how to add registers in `const.py`, and troubleshooting.

## Issues

Report problems on the
[issue tracker](https://github.com/acdcnow/Danfoss-ECL-310-for-Home-Assistant/issues) with debug
logging enabled:

```yaml
logger:
  default: info
  logs:
    custom_components.danfoss_ecl310: debug
    modbus_connection: debug
```

*Not affiliated with Danfoss. "Danfoss" and "ECL" are used only to identify the hardware this
integration controls. All trademarks are the property of their respective owners.*
