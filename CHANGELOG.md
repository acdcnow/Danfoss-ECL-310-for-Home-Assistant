# Changelog

All notable changes to this integration are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.8.2] - 2027-01-02

Adds an alarm indicator, the validation checks for the Marketplace catalog and tests against a
simulated controller.

### Added

- **Alarm indicator.** A binary sensor on the Diagnostics device shows whether the controller reports
  an alarm, for all three applications. Its `active_alarms` attribute lists the alarm numbers. What a
  number means depends on the application and is shown on the controller. Alarms are only read, not
  cleared.
- **Validation on GitHub.** hassfest and the HACS action run for every push and pull request and once
  a day. Both are required for the Marketplace catalog.
- **Tests against a simulated controller.** They set the integration up inside Home Assistant and cover
  setup, outages, writing, the alarm indicator and the weekly program.

### Changed

- The form of `import_weekly_program` offers the controller as a field instead of a target, as
  hassfest requires. Existing calls with `target: device_id` keep working.

### Fixed

- Changing the address of a controller ended with the untranslated text `reconfigure_successful`.

## [1.8.1] - 2027-01-01

Makes setup find the controller's application and report connection problems more clearly.

### Added

- **Setup finds the application by itself.** It reads the application from the controller and asks
  for it only if the controller does not report one. An application without a profile is named, with
  a link to request it. The name includes the letter and the version, for example P330.7 V03.
- **Warning about a wrong application.** A repair issue appears if the controller runs another
  application than the one the entry was set up for. Nothing is changed automatically.
- **Help texts and clearer errors during setup.** Each field is explained, and a failed connection
  says whether there was no connection, no answer in time or an answer from another device.

## [1.8.0] - 2026-12-31

Adds translated entity and device names, a diagnostics download and controller recognition by serial
number.

### Added

- **Translated names for entities and devices.** On a Home Assistant system set to German, Spanish,
  French or Italian, the entities and the devices of all three applications now have names in that
  language, for example *Grenze: Vorlauf max.* on *Heizkreis 1* in German.
  Entity ids stay English in every language: existing entities keep the id they have, and new ones
  are named after the English text, so the dashboards in this repository keep matching.
- **Diagnostics download.** It lists the raw value of every register the integration reads. The IP
  address, the name and the serial number are left out.
- **Tests run on GitHub** for every push and pull request.

### Changed

- The names moved from the code into the translation files. Every entity with a status text has its
  own translation entry now, holding its name and its states.
- **Settings are listed under Configuration.** This covers the numbers except comfort and setback,
  the switches and the weekly-program times, also on existing installations. Entity ids do not
  change. An action that targets a whole device or area no longer includes these entities; name them
  directly instead.
- **A controller is recognised by its serial number** instead of its IP address. Adding a known
  controller again under a new address updates the address of its entry. Existing entries switch
  over on the next start; entities, ids and history are not affected.
- **Sensors that repeat a number are disabled on new installations**, for example `Set: Comfort
  (Read)`. Existing installations keep them. The P330.7 dashboard shows the numbers instead.

### Fixed

- The service `import_weekly_program` described circuit 2 as DHW only; on P330.7 it is heating
  circuit 2. Corrected in English and German.
- Three French state texts had lost their accents (`R?duit`, `Pr?confort`, `Pr?r?duit`).

## [1.7.0] - 2026-12-31

Splits the overloaded Configuration device into topic-based child devices without renaming any
entity.

### Changed

- **A247.1 Configuration split.** Configuration carried 155 entities. The weekly programs now live
  on **Heating Schedule** (7 day sensors + 42 time cells), **DHW Schedule** (49) and **Circulation
  Pump P3 Schedule** (49). The three polling sliders moved to **Polling Intervals**, leaving only
  the four controller-wide switches and the power failure duration (5 entities) on **Configuration**.
- **A230.1 schedules moved to schedule devices.** The read-only day sensors now live on **Heating
  Schedule** and **Relay P2 Schedule**.
- **Entity names, entity IDs and unique IDs unchanged.** The moved entities keep their entity names
  (for example `Schedule: Heating Monday P1 Start`, `Interval: Status`) and explicit
  `configuration_...` entity IDs, so existing installations keep their registry entries and fresh
  installations keep the established IDs for dashboards and automations.

## [1.6.1] - 2026-12-31

Bug-fix release for unconnected temperature inputs.

### Fixed

- **Unconnected temperature sensors showed 192.0 °C instead of no value.** Danfoss temperature
  inputs report the universal 192.00 °C "no sensor" marker when nothing is wired to them - the
  controller's own display shows `--`. Sensors now decode that raw value (`19200`) to `None`, so
  Home Assistant shows them as unknown instead of a bogus temperature. This fixes in particular
  `sensor.sensors_temp_room_eca_a` (`Temp: Room (ECA A)`), which has no ECA room unit connected on
  A247.1, and applies to the optional temperature inputs of all three profiles.

## [1.6.0] - 2026-12-31

Adds the weekly program of the A247.1 DHW circulation pump P3.

### Added

- **A247.1 circulation pump P3 weekly program.** The controller's `Schedule circ. P` menu is exposed
  as circuit 3 in the parameter block 3310 ff. (registers 3309-3374). A247.1 now creates seven
  weekday sensors and 42 editable time entities for `Circulation Pump P3` on the **Configuration**
  device, and `danfoss_ecl310.import_weekly_program` accepts `circuit: 3`. P330.7 and A230.1 keep
  their two circuits.

### Documentation

- Updated the README, the bundled `dashboards/ecl310-weekly-program.yaml` and its notes for the
  third circuit (126 editable time cells on A247.1).

## [1.5.1] - 2026-12-31

Bug-fix release for issue #13, bundling the P330.7 weekly-program dashboard from PR #14.

### Added

- **Dashboard for the P330.7 weekly program** (`dashboards/p330-7/ecl310-p330-7-weekly-program.yaml`):
  both heating circuits with a day overview, one card per weekday and the import buttons. The
  entity ids were checked against a P330.7 (98 entities).

### Fixed

- **A247.1 return limit scaling.** `Temp: Return Limit (Active)` (register `11254`) is now decoded
  in hundredths of a degree (`scale: 0.01`), so raw `5000` shows as `50.0 °C` instead of `5000`
  (issue #13, also reported for A230.1 in #12).
- **Three non-A247.1 entities removed.** `Curve: Lower Y Value` (`conf_curve_y_low`, register
  `11608`), `Curve: Upper Y Value` (`conf_curve_y_high`, register `11609`) and
  `Set: DHW Adaptation Time` (`conf_dhw_adapt_time`, register `12067`) were exposed on A247.1 by
  mistake: in the Danfoss A247/A347 guide, parameters 11609/11610 (Low Y/High Y) are A347.x only
  and 12068 (Flow T adapt time) is A247.3/A347.2 only. They no longer cause failed register reads
  or remain unknown; obsolete entity registry entries are removed on setup.

### Documentation

- Clarified the weekly-program rules in the README: a same start and stop leaves a period unused
  only for a non-midnight time (e.g. `06:00`/`06:00`), while `00:00`/`00:00` written from Home
  Assistant stores `00:00`-`24:00` and runs all day.

## [1.5.0] - 2026-12-28

The full release of the 1.4.0 series and the first stable release since 1.3.4. It completes the
A247.1 register map, adds the switch platform, makes the weekly program editable on A247.1 and on
both heating circuits of P330.7, and adds the **A230.1** application profile, which reads its weekly
program through the day sensors. The detailed entries of the pre-release series are kept below.

### Added

- **A230.1 profile** for a single weather-compensated heating circuit without DHW. The room setpoints
  and the heat curve are writable; everything else, including the weekly programs, is read-only.
- **Weekly program on P330.7.** Both heating circuits get the seven day sensors and the 42 editable
  time cells each, on the device of their circuit, and `danfoss_ecl310.import_weekly_program` accepts
  circuit 1 or 2 for them. The registers are the ones of A247.1: heating circuit 1 starts at 3110 and
  heating circuit 2 at 3210, which the controller's interface confirms (parameters 3120/3121 to
  3170/3171, and 3220/3221 to 3270/3271).
- **Editable weekly program on A247.1.** Seven day sensors show the comfort periods of each circuit
  as a time range; 42 time entities per circuit make the three periods editable cell by cell, and
  `danfoss_ecl310.import_weekly_program` copies the timetable of a Home Assistant Schedule helper
  into a circuit in one step. `dashboards/ecl310-weekly-program.yaml` lays the 84 cells out as a
  table.
- **Switch platform.** Twelve A247.1 parameters the controller stores as OFF or ON, such as the
  blocking protection of pump and valve, the optimised stop, pump off and the circulation control,
  are switch entities.
- **Completed A247.1 register map.** Optimisation, pump and actuator protection, the extended
  return temperature limit, heat curve limits and parallel operation, summer and winter filters, the
  summer/winter changeover, DHW charging window, circulation, valve control loop and the
  antibacterial function, the demand offsets and the power failure duration.

### Changed

- The weekday order of a weekly program is a property of the application profile
  (`schedule_days`). It stays Monday first, as the Danfoss communication description lists it. The
  P330.7 web interface prints parameter numbers one weekday higher (Monday as 3120), but its day
  names agree with these: changing its Monday cell changed Monday here.
- **DHW settings have a device of their own.** Every DHW parameter now lives on the new **DHW
  Circuit** device instead of sharing **Controls** with the heating circuit. Entity ids and unique
  ids are unaffected; an existing entity moves to the new device.
- **Rarely changed settings moved to the settings group.** They were polled every 30 s with the
  status registers, which the additions would have made a long cycle. The fourteen setpoints that
  are tuned while watching the flow temperature stay on the 30 s cycle, and the status group now
  reads fewer blocks than before.

### Fixed

- `danfoss_ecl310.import_weekly_program` re-reads the weekly program after a failed write, so the
  table shows what the controller actually holds instead of the values from before the import.
- **A247.1 labels, ranges and decoding.** Registers `11181`/`11182` are the max./min. room
  temperature influence, not return limits; the comfort and setback setpoints use the 5-40 °C room
  range the controller accepts, and the pump frost protection and pump start temperatures use the
  ranges of the Danfoss application guide VI.LG.S6.03.
- **Negative setpoints were read as large positive values.** The writable setpoints are polled as
  signed registers now, so a pump frost protection of -5 °C reads as -5 rather than 65531.

### Pre-releases

* `1.4.0-beta.1` (2026-12-06) - DHW demand offset, README rewrite.
* `1.4.0-beta.2` - A247.1 register map extended, writable DHW charging settings, room-influence and
  setpoint fixes.
* `1.4.0-beta.3` - demand offset of the heating circuit, ranges and labels checked against
  VI.LG.S6.03.
* `1.4.0-beta.4` - summer/winter changeover, DHW antibacterial function, weekly program as day
  sensors.
* `1.4.0-beta.5` - switch platform, optimisation, pump and actuator protection, return limit, heat
  curve limits, filters, DHW valve loop.
* `1.4.0-beta.6` (2026-12-06) - editable weekly program: time platform, import service,
  weekly-program dashboard.
* `1.4.0-beta.7` (2026-12-07) - import re-reads the program after a failed write, documentation for
  the weekly program.
* `1.4.0-beta.8` (2026-12-15) - weekly program on both P330.7 heating circuits, weekday order as a
  profile property.

## [1.4.0-beta.8] - 2026-12-15

Pre-release. The weekly program of P330.7 was read from the controller's interface but not yet
written back from Home Assistant, and the weekday order is not confirmed on the controller.

### Added

- **Weekly program on P330.7.** Both heating circuits get the seven day sensors and the 42 editable
  time cells each, on the device of their circuit, and `danfoss_ecl310.import_weekly_program` accepts
  circuit 1 or 2 for them. The registers are the ones of A247.1: heating circuit 1 starts at 3110 and
  heating circuit 2 at 3210, which the controller's interface confirms (parameters 3120/3121 to
  3170/3171, and 3220/3221 to 3270/3271).

### Changed

- The weekday order of a weekly program is a property of the application profile
  (`schedule_days`). It stays Monday first, as the Danfoss communication description lists it. The
  P330.7 web interface prints parameter numbers one weekday higher (Monday as 3120), but its day
  names agree with these: changing its Monday cell changed Monday here.

## [1.4.0-beta.7] - 2026-12-07

A documentation release for the weekly program, with one fix in the import service.

### Fixed

- `danfoss_ecl310.import_weekly_program` re-reads the weekly program after a failed write, so the
  table shows what the controller actually holds instead of the values from before the import.

### Documentation

- The weekly program section of the README walks through the whole workflow: how the entity ids are
  formed, filling a cell, the dashboard card, the unused and midnight conventions, and the
  schedule-helper import with its response, an automation and the cases it refuses.
- The troubleshooting section gained an entry for each of those failures: a block that never
  answers, a single cell stuck at `unknown`, a stop that comes before its start, and a weekday with
  more ranges than the controller holds.

## [1.4.0-beta.6] - 2026-12-06

The weekly program becomes editable. It has been readable since 1.4.0-beta.4; the controller stores
every start and stop in a register of its own, and a time entity is the entity that holds exactly
that, so the table is edited in place.

### Added

- **Time platform.** 42 time entities per circuit, heating and DHW, one per start and stop of the
  three comfort periods of each weekday: `Schedule: Heating Monday P1 Start` and so on. A change
  writes its register immediately, keeps the period inside one day, and re-reads the block so the
  entity shows what the controller took rather than what was sent.
- **`danfoss_ecl310.import_weekly_program`.** Copies the timetable of a Home Assistant **Schedule**
  helper into a circuit. The helper is read through `schedule.get_schedule`, so the timetable stays
  maintained in one place. Fields: `source`, `circuit` (1 heating, 2 DHW) and `dry_run`. A weekday
  with more than three ranges is an error rather than a truncation, overlapping ranges are written
  with a warning, and `dry_run` answers with the plan per weekday while writing nothing.
- **`dashboards/ecl310-weekly-program.yaml`** lays the 84 cells out as a table, one card per
  weekday, with two buttons for the import service.
- **`weekly.py`** holds the HHMM conversion and the unused-period rules, shared by the day sensors,
  the time entities and the service.
- **`services.yaml`** describes the service form, and all five translations gained the service texts
  and seven new error messages.

### Changed

- The day sensors label their periods through `weekly.describe` instead of a formatter of their own.
  Their output is unchanged.

### Notes

- A period is unused when its start and stop are the same, for example `06:00` and `06:00`.
  `00:00` as a stop means midnight, so `00:00`-`00:00` is a period that runs all day. A stop that
  comes before its start is refused: the program is one day long, so a period cannot cross midnight.
- The new registers have not been exercised on hardware yet, like the rest of the beta.2 to beta.5
  addresses.

## [1.4.0-beta.5] - 2026-12-06

Closes the remaining gaps against the appendix *Übersicht Parameter-ID* of **VI.LG.S6.03**. Ranges,
units and the OFF values are taken from it unchanged.

### Added

- **Switch platform.** Twelve OFF/ON parameters are new switch entities instead of two-position sliders: blocking protection of pump and valve (`11021`/`11022`), optimised stop (`11025`), pump off (`11020`), priority of the return limit (`11084`), pump demand (`11049`), circulation control and circulation pump (`12053`/`12054`), broadcast of the flow setpoint for the heating and the DHW circuit (`11499`/`12499`), continue application (`10911`) and screed drying (`11909`).
- **Optimisation of the heating circuit.** `Set: Ramp Function` (`11012`, OFF or 1-99 min), `Set: Building Factor` (`11013`, OFF or 10-59) and `Set: Adaptation Time` (`11014`, OFF or 1-50 s).
- **Pump and actuator protection.** `Set: Pump Run-on` (`11039`, 0-99 min), `Set: Motor Protection (Heating)` (`11173`, OFF or 10-59 min) and `Set: Min. Impulse (Heating)` (`11188`, 2-50).
- **Extended return temperature limit.** Upper and lower difference (`11146`/`11147`, OFF or 1-30 K), delay (`11148`, 1-99 min) and lowest temperature (`11149`, 10-50 °C).
- **Heat curve limits and parallel operation.** Lower and upper Y value (`11608`/`11609`, 10-120 °C) and parallel operation (`11042`, OFF or 1-99 K).
- **Summer and winter filters.** `Set: Summer Filter` (`11394`) and `Set: Winter Filter` (`11398`), OFF or 1-300.
- **DHW charging window and circulation.** Maximum charging time (`12043`, OFF or 1-100 min), blocking time (`12044`, 1-250 min), pump start temperature (`12049`, 5-40 °C) and circulation delay (`12058`, 0-30 min).
- **DHW adaptation, motor protection and valve loop.** Adaptation time (`12067`, OFF or 1-50 s), motor protection (`12173`, OFF or 10-59 min), `Xp` (`12183`, 5-250 K), `Tn` (`12184`, 1-999 s), run time (`12185`, 5-250 s), neutral zone (`12186`, 1-9 K) and minimum impulse (`12188`, 2-50), mirroring the heating circuit.
- **`Set: Power Failure Duration`** (`10513`, 5-3000 min) as a controller setting.

### Changed

- **DHW settings have a device of their own.** Every DHW parameter now lives on the new **DHW Circuit** device instead of sharing **Controls** with the heating circuit. Entity ids and unique ids are unaffected; an existing entity moves to the new device.
- **Rarely changed settings moved to the settings group.** They were polled every 30 s with the status registers, which the additions would have made a long cycle. The fourteen setpoints that are tuned while watching the flow temperature stay on the 30 s cycle, and the status group now reads fewer blocks than before this release.
- **`switch.py` is a new platform** next to the number, select and sensor platforms.

### Not exposed on purpose

The enumeration parameters - optimisation size, actuator type, external override and external operating mode, the counter signal, its unit and the reaction to a power failure - are documented with their choices but not with the value that has to be written for each. Sending a guessed code would reconfigure the controller silently, so they stay out until a read-back on hardware pins the encoding down.

## [1.4.0-beta.4] - 2026-12-06

Adds the date-based and scheduled settings the A247 guide documents, and reads the weekly program.
Ranges and addresses again follow **VI.LG.S6.03**; the weekly program is the one block the guide
describes as a menu (chapter 3.7) but not as parameters, so it is read on its own and stays read-only.

### Added

- **Summer and winter changeover.** `Set: Summer Start Month`, `Set: Summer Start Day`, `Set: Winter Start Month` and `Set: Winter Start Day` (registers `11391`, `11392`, `11395`, `11396`) plus `Set: Winter Cut-out` (register `11397`, OFF or 1-50 °C). Together they decide when the controller stops heating for the summer and when it starts again.
- **DHW antibacterial function.** `Set: Disinfection Weekdays` (bitmask, Monday 1 to Sunday 64, 0 = off), `Set: Disinfection Start` (hours, half-hour steps), `Set: Disinfection Duration` (10-600 min) and `Set: Disinfection Temperature` (0-110 °C, 0 = off) write registers `12121` to `12124`, the *LEGIO Desinfektion* menu of the DHW circuit.
- **Weekly program as sensors (experimental).** Seven sensors per circuit, one per weekday, show the comfort periods of the A247.1 weekly program (`06:00-20:00`, `off`, or a comma separated list) with each period repeated in the `period_1` to `period_3` attributes. They are read by a fourth coordinator on a fixed 900 s interval from a register block Danfoss does not list as an application parameter, so they are read-only and may stay unavailable on a controller that does not answer that block; every other entity is unaffected if so.

### Changed

- Home Assistant now sees four coordinators for A247.1. The schedule coordinator has no interval entity on purpose: its block is polled slowly and its failure must not be confused with a controller that is not reachable.

## [1.4.0-beta.3] - 2026-12-06

Verified against the appendix *Übersicht Parameter-ID* of the Danfoss application guide **VI.LG.S6.03**
(ECL Comfort 210/296/310, application A247/A347), which lists every parameter with its setting range
and factory setting.

### Added

- **Demand offset of the heating circuit.** `Set: Demand Offset (Heating)` writes register `11016` (Danfoss parameter `11017`), the counterpart of the DHW circuit's offset. The guide documents the range as OFF or 1 to 20 K with OFF as the factory setting. It also states that setting a value on *both* demand offsets switches the function off, so the two entities are documented as mutually exclusive.

### Fixed

- **Demand offset range.** The DHW demand offset was limited to 0-30 K. The guide specifies OFF (stored as 0) or 1-20 K, so anything above 20 K would have been rejected by the controller. The entity is now `Set: Demand Offset (DHW)` and the read-back `Set: Demand Offset (DHW, Read)`.
- **Pump protection ranges.** The guide lists the pump frost protection as whole degrees, OFF or -10 to 20 °C, and the pump start temperature as 5 to 40 °C. The number entities allowed -10 to 30 °C and -10 to 60 °C. Both now use the documented ranges, and the circulation pump frost protection is limited to -10 to 20 °C as well. This settles the range question of issue #4 for these three entities.

### Changed

- **Setting ranges now cite an official source.** The valve control loop (`Xp` 5-250 K, `Tn` 1-999 s, run time 5-250 s, neutral zone 1-9 K), the return limit curve (`X1`/`X2` -60 to 20 °C, `Y1`/`Y2` 10 to 150 °C), the return influence (-9.9 to 9.9) and the DHW charging settings (charge difference 1-50 K, stop difference -50 to 50 K, start difference -50 to -1 K, return limit 10-110 °C, maximum charge temperature 10-110 °C) match the appendix exactly.

## [1.4.0-beta.2] - 2026-12-06

### Added

- **A247.1 register map extended.** The following registers are now read, mostly as diagnostic entities: the two circuit states (`4210`/`4211`, where each circuit sits in its weekly program: setback, pre-comfort, comfort, pre-setback), the return temperature limit of the heating circuit and its curve (`11027`, `11030` to `11033`), the return influence factors (`11034`/`11035`), the return adaptation time (`11036`), the return limit in force (`11254`), auto saving (`11010`), heat-up boost (`11011`), DHW priority (`11051`), the valve control loop `Xp`, `Tn`, run time and neutral zone (`11183` to `11186`), the DHW return influence factors and adaptation time (`12034` to `12036`), and the ECA 30 room temperature (`10212`, disabled by default).
- **Writable DHW charging settings and heating frost protection.** `Set: Frost Protection (Heating)` (5-40 °C), `Set: Return Temperature (DHW)` and `Set: Max Charge Temperature` (10-110 °C), and `Set: Charge Difference`, `Set: Stop Difference` and `Set: Start Difference` for the DHW circuit. The three differences are relative to the DHW setpoint and are the values that decide how far the tank is charged above it and how far it may fall below it before charging restarts.

### Fixed

- **Room-influence sensors were mislabelled as return limits.** Registers `11181`/`11182` are the max./min. room temperature influence (ECL parameters `11182`/`11183`), not a day/night return limit. The two sensors were named `Limit: Return (Day)` and `Limit: Return (Night)` and carried a temperature unit, which the values do not have. They are now `Limit: Room Influence Max` and `Limit: Room Influence Min` without a unit, matching the P330.7 profile. Keys, unique ids and registers are unchanged.
- **Comfort and setback setpoints allowed 10-90 °C.** Registers `11179`/`11180` are the *room* temperature setpoints (ECL parameters `11180`/`11181`), which the controller accepts from 5 to 40 °C; a value above 40 °C is rejected. Both number entities now use that range, and the read-back sensor of the comfort setpoint is named `Set: Comfort Target (Read)` instead of `Set: Flow Target (Read)`.
- **Negative setpoints were read as large positive values.** The writable setpoints are polled as signed registers now, so a pump frost protection of -5 °C reads as -5 rather than 65531. This affects the existing `Set: Pump Frost Protection` and the new DHW differences.

## [1.4.0-beta.1] - 2026-12-06

### Added

- **Demand offset of the DHW circuit for A247.1.** `Set: Demand Offset` writes the DHW circuit's demand offset, Danfoss's *Bedarfserhöhung* (parameter `12017`, register `12016`), and `Set: Demand Offset (Read)` shows the value the controller holds. The parameter raises the flow temperature the DHW circuit asks for, which gives the mixing valve more margin when the measured flow stays a few degrees below the calculated target; the range is 0 to 30 K. Both entities are new, so no existing key, unique ID or register changes and existing installs keep their entity IDs.
- **Register caveat.** The address follows the documented ECL rule that parameter *n* is served at register *n - 1*, and the value is read as whole kelvin. Neither has been confirmed on a controller yet: if the read-back shows ten times the value the controller's own display shows, the register counts tenths and the scale has to become 0.1. The read-back sensor exists so that can be seen before the number entity is used in earnest.

### Changed

- **Documentation.** The README was rewritten for a consistent presentation: the Home Assistant Marketplace is the only installation path described, no emoji or other decorative icons are used, the unreachable-controller log behaviour is described accurately (one info line when the controller becomes unavailable, one when it recovers), and support, license and trademark sections were added. The dashboard guides now reference the Marketplace for the Plotly Graph Card. The documentation change itself touches no code.

## [1.3.4] - 2026-12-04

### Changed

- **An unreachable controller is no longer logged as an error.** The coordinators now raise `UpdateFailedUnreachable`, which Home Assistant 2026.12 logs as one info line (`<entry> <group> is unavailable`) instead of an error with a traceback, so a controller that is switched off for the summer does not fill the log. Entities go unavailable exactly as before and recover on the next successful poll. On 2026.11, which has no such class, the import falls back to `UpdateFailed`, so the minimum Home Assistant version stays at 2026.11.0.

### Added

- **Marketplace metadata.** `manifest.json` now declares `connectivity: ["modbus"]` (the value the core modbus integration uses), so the connectivity filter of the Home Assistant Marketplace can find the integration. The installation section of the README is wrapped in `ha-marketplace:exclude-start` / `ha-marketplace:exclude-end` so the Marketplace page, which has its own install button, does not repeat the GitHub steps.

## [1.3.3] - 2026-12-04

### Fixed

- **A247.1 sensor labels of S2, S4, S5 and S6.** According to the A247 application diagram (issue #5), S2 (`10201`) is the DHW return, S4 (`10203`) the DHW flow, S5 (`10204`) the heating return and S6 (`10205`) the upper DHW storage temperature. The entities were labelled `Temp: Room (S2)`, `Temp: DHW (S4)`, `Temp: S5` and `Temp: S6`. Only the names change: keys, unique ids, register addresses and scaling stay, so existing installs keep their entities, and the setup is untouched. Registers `11181`/`11182` and the writable range of `11179`/`11180` are left alone for now: issue #5 reads them as room-influence factors and room setpoints, issue #4 as return limits and flow setpoints.

## [1.3.2] - 2026-11-24

### Added

- **Dashboard for the P330.7 application** in `dashboards/p330-7/`. Two views: **ECL 310** (master circuit, heating circuits 1 and 2 with history, the two M-Bus meters; with the expert switch also the heating curves as graphs clipped to the minimum and maximum flow temperature, all curve points, limits, influences, manual modes and the system information) and **Hydraulik** (live hydraulic diagram with pipes coloured by pump state, valve arrows and an orange actual flow when it is more than 5 K off target). It uses built-in Home Assistant cards plus the Plotly Graph Card (Marketplace). `ecl310-p330-7-helpers.yaml` provides `input_boolean.expert_mode` and two template sensors (actual minus target flow). The integration code is unchanged.

## [1.3.1] - 2026-11-16

### Fixed

- **P330.7 temperatures had no long-term statistics.** The measured temperatures (outdoor S1, flow S3/S4/S9, return S5/S6/S7, the ECA and room sensors, the accumulated outdoor temperature, the flow targets and the two meters' supply and return temperatures) now carry `state_class: measurement`, so Home Assistant keeps their mean, minimum and maximum over time instead of only the short recorder history. The read-back settings (limits, set values, curves) are not measurements and stay without. `A247.1` is unchanged.

## [1.3.0] - 2026-11-16

### Added

- **Writable operating mode on P330.7.** A new `select` platform adds `Mode: Operating Mode (Select)` to heating circuits 1 and 2 with the options Schedule, Comfort, Setback and Frost protection (codes 1...4, Danfoss communication description section 6.4). It writes the holding register at the address the mode sensor reads (4200 / 4201) and shows the new choice at once; a code the selector does not offer, such as manual operation, reads as unknown. A profile lists its selects in the new `Application.selects`; `A247.1` has none, so it keeps exactly its entities.
- **Selectable application.** The setup form has a new **Application** field. The register map is
  now a profile in the new `applications.py`; sensors, numbers and valve movement sensors are created
  from the profile of the entry. `A247.1` is the default and keeps the existing register map unchanged.
- **The setup checks the controller's application key and subtype** (registers 2060 / 2061) when a
  profile declares an expected value, and refuses a mismatch. `A247.1` declares none, so it behaves as
  before.
- **32-bit register values.** A register reference can span several registers (`count: 2`, high word
  first), block planning and decoding handle it, and sensors can carry a `state_class`
  (`total_increasing` for an energy meter). Existing entries are unaffected: they all use one register.
- **Per-entity devices.** An entry can name its device with `device_group`; the movement sensors and the
  number entities honour it. Without it the grouping is unchanged.
- **P330.7 profile** for a master circuit with two heating circuits as sub-circuits (no DHW),
  selectable in the setup form. Its entities are grouped on `Master Circuit`, `Heating Circuit 1` and
  `Heating Circuit 2` devices: temperatures S1/S3/S4/S5/S9 (S6/S7 and the ECA room sensor are optional
  and disabled by default), modes, pumps P1-P3, valves M1-M3 with movement sensors, limits and
  read-backs, heat curves and slopes, and writable comfort/setback room setpoints for both heating
  circuits. The M-Bus energy meters 1 and 2 are on a `Meters` device, the system information includes
  the application version and subtype, and the serial number is the 32-bit value in registers 35 and
  36 (323790 on the test controller). Register addresses follow the Danfoss P330 parameter table
  (ID - 1) and Danfoss's communication description, and were read back from a P330.7 controller.

### Changed

- Config entries without an `application` value are treated as A247.1, so existing installs need no
  migration and keep their entity ids.
- Reconfigure keeps the entry's application and refuses a controller that runs a different one.

### Fixed

- **Integration icon showed a clipped "D".** The icon was a cropped, off-centre fragment of the Danfoss logo; it is now the complete "D", centred on a transparent square with a small margin (256x256 and 512x512). `logo.png` and `dark_logo.png` are unchanged.

## [1.2.4] - 2026-11-07

### Fixed

- **`Limit: Summer Cutout` was reading the setback setpoint.** 1.2.3 moved the sensor to register
  `11180`, which holds the **setback** setpoint (Danfoss parameter `11181`, tenths of a degree), so
  a `19.0 °C` setback came through as `190`. The summer cut-out is parameter `11179`, and an ECL
  parameter *n* is served at the zero-based register *n - 1*, so the cut-out lives at **`11178`** -
  the register 1.2.2 already read. The sensor reads `11178` again and keeps the whole-degree
  decoding (`0...50 °C`, `0` = OFF) that 1.2.3 introduced.

## [1.2.3] - 2026-11-07

### Fixed

- **`Limit: Summer Cutout` was shown ten times too small** - `20 °C` on the controller appeared as
  `2.0 °C`. The limit is a **whole-degree** value in the range `0...50`, with `0` meaning **OFF**,
  not a tenth-degree setpoint, so it must not be multiplied by `0.1`. It now uses `scale: 1` and
  shows the value the controller's display shows.

### Changed

- **`Limit: Summer Cutout` now reads register `11180`** instead of `11178`. Danfoss documents the
  parameter as `11179`; `11180` is the address that answers the cut-out on the controller this
  integration was verified against.
- `Limit: Summer Cutout` no longer suggests one decimal place and is no longer decoded as a signed
  register: the limit cannot go below `0`, so the state is the plain whole-degree reading.
- **The minimum Home Assistant version is now 2026.11.0** (`hacs.json`). 1.2.0–1.2.2 required
  2026.9.0.
- **Setup and unload follow the 2026.11 config entry API.** `async_setup_entry` and
  `async_unload_entry` return `None`; a platform that cannot be unloaded raises through
  `async_unload_platforms_or_raise` instead of reporting a bare `False`.
- **The controller device is registered with `async_get_or_create_from_info`.** `DeviceInfo` and
  `ChildDeviceInfo` are dataclasses in 2026.11, so the controller's `DeviceInfo` is passed whole
  rather than unpacked into keyword arguments, and an identity register the controller did not
  answer is now left unset instead of being written as `None`.
- **The manifest declares the integration category `climate.thermostats_heating`**, so the
  integration is browsable under *Climate › Thermostats & heating*.

## [1.2.2] - 2026-10-09

### Fixed

- **`Limit: Summer Cutout` pointed at the wrong register.** It read `11189`, but the controller
  reports the summer cut-out on **`11178`**. The sensor never answered, which is why every poll
  logged `2 register(s) did not answer this cycle: flow_target_calc, summer_cutout`. It now reads
  `11178`.
- **`Temp: Flow Target (Calc)` pointed at the wrong register.** The calculated flow target is on
  **`11252`**; `11253` was off by one, so this sensor was the other half of the same *did not
  answer* warning. It now reads `11252`.
- **Three temperatures were decoded with the wrong scale** and read 10-100x too large:
  `Temp: Flow Target (Calc)` showed `246.30` instead of `24.63`, and `Temp: Outdoor (Acc.)` /
  `Temp: Reference Place` showed `1619.0` / `2463.0` instead of `16.19` / `24.63`. These are
  hundredths-of-a-degree registers, so they now use `"scale": 0.01`.

### Added

- **`Temp: Outdoor (Acc.)`** - the accumulated (filtered) outdoor temperature, register `11099`.
- **`Temp: Reference Place`** - register `11500`.
- **Pump protection and start temperatures**, registers `11076`, `11077` and `12075`. Each is
  available both as a read-only sensor and as a writable number, mirroring the comfort/setback
  pair:
  - `Set: Pump Frost Protection` / `Set: Pump Frost Protection (Read)` (`11076`)
  - `Set: Pump Start Temperature` / `Set: Pump Start Temperature (Read)` (`11077`)
  - `Set: Circ Pump Frost Protection` / `Set: Circ Pump Frost Protection (Read)` (`12075`) - the
    circulation pump's frost-protection temperature ("Pump-Zirk. Temp-Frost").

  The numbers sit on the **Controls** device, their read-backs on **Diagnostics**, and the two
  outdoor readings on **Sensors**.

### Changed

- `Temp: Flow Target (Calc)`, `Temp: Outdoor (Acc.)` and `Temp: Reference Place` now suggest
  **two** decimal places.
- The **brand images** are now the Danfoss logo: the light and dark wordmark replace the previous
  custom artwork, and the integration icon is the Danfoss "D". All six images (`logo`, `dark_logo`
  and `icon`, each with an `@2x` twin) are transparent PNGs in the sizes Home Assistant expects.

### Notes

- The two corrected sensors keep their keys, so their entity IDs and history are unchanged - only
  the register they read moved.
- The **pump** protection/start temperatures are still declared as whole degrees. If one of them
  reads 10x or 100x too large on your controller, give it the matching `"scale"` in `const.py`
  (`0.1` or `0.01`) - the same fix that was applied to the three temperatures above.
- The new pump numbers default to `-10...30 °C` (frost protection) and `-10...60 °C` (start
  temperature). Verify the permitted range for your application and adjust `min`/`max` in
  `const.py` if it differs.

## [1.2.1] - 2026-09-29

### Fixed

- **The dashboard no longer needs helper entities.** It used to read three template sensors
  (`sensor.heizung_betriebsstatus`, `sensor.heizung_regelabweichung`,
  `binary_sensor.heizung_sensorstoerung`) from `dashboards/ecl310-helpers.yaml`. If that package was
  not installed - which is easy to miss - those cards showed *entity not available* instead of the
  dashboard. The operating state now comes from the integration's own mode entities, the warning cards
  are plain `state: unavailable` conditions and the trend tile shows the flow temperature, so nothing
  on the dashboard depends on a template any more.
- `sensor.ecl310_mode_manual_pump_p1` was addressed as `..._mode_manual_pump_1` in the dashboard and
  in its preview, so that row was silently dropped.

### Changed

- `dashboards/ecl310-helpers.yaml` now contains only `input_boolean.expert_mode` - the one thing an
  integration cannot create and Lovelace cannot work without. If you installed the previous version,
  the three template sensors can be deleted (the dashboard no longer reads them).
- The dashboard's header banner was removed; the badges carry the same live values.
- `dashboards/README.md` now explains the difference between *entity not available*, *unknown* and
  *unavailable* - the second one means the controller did not answer that register.

### Notes

- The summer-cutout banner went away with the template sensors. While the controller is off for the
  summer, the operating mode tile shows **Standby**.

## [1.2.0] - 2026-09-29

The transport layer was rewritten: the controller is no longer read through the integration's own
socket but through Home Assistant's built-in **Modbus** integration.
**Home Assistant 2026.9 or newer is required** - on anything older the integration does not load.

### Added

- **Lovelace dashboard** in [`dashboards/`](dashboards): a sections view with a standard view
  (temperatures with bar gauges, setpoints, storage gauge, operating states, 72 h history) and an
  expert view (heating curve with the current operating point, curve setpoints, limits, valves and
  pumps, maintenance/diagnostics), switched by `input_boolean.expert_mode`. Ships with the helper
  package the dashboard needs and an offline preview of both views.
- **Five devices:** entities are grouped onto the controller plus the child devices *Controls*,
  *Sensors*, *Pumps*, *Configuration* and *Diagnostics*.
- **Reconfigure** flow: the controller's IP address can be changed from the integration's menu
  instead of deleting and re-adding the entry.
- The controller's **serial number, firmware and hardware revision** now reach the device registry.
  They never appeared in 1.1.x, because the sensors holding them were registered as disabled and so
  never ran.
- `strings.json`, config-flow translations and the integration's own brand images.

### Changed

- The controller is read through `homeassistant.components.modbus.async_get_unit` instead of a
  private `AsyncModbusTcpClient`, so the connection is shared with every other Modbus integration on
  the same controller.
- Registers are read in **batched blocks** (`device.py`): neighbouring addresses are one Modbus
  request, and a block that fails only blanks its own registers instead of the whole cycle.
- A controller that stops answering marks its entities `unavailable` instead of reporting no value.
- A rejected setpoint write raises a visible error instead of failing silently.
- `hacs.json` now requires Home Assistant **2026.9.0**.
- **Entity IDs and unique IDs are unchanged**, so an upgrade from 1.1.x keeps every id (and your
  history, automations and customisations). On a *fresh* install the child device's name becomes part
  of newly created entity ids - for example `number.controls_set_target_comfort` - because Home
  Assistant prefixes the device name for entities that use it. See the README for the details.

### Removed

- `modbus_client.py`, replaced by `device.py`.
- The pymodbus version juggling 1.1.x needed to stay compatible.
- The outdated claim that the integration offers Climate entities: the setpoints have always been
  `number` entities.

### Pre-releases

* `1.2.0-beta.1` (2026-09-19) - the Modbus integration rewrite, `device.py`, batched reads.
* `1.2.0-beta.2` - brand images shipped with the integration.
* `1.2.0-beta.3` (2026-09-29) - entities grouped onto five devices.

## [1.1.9] - 2026-02

### Fixed

- Manifest version and a handful of register definitions.

## [1.1.8] and earlier

Temperatures, pump and valve states and operating modes were read directly over TCP with pymodbus.
