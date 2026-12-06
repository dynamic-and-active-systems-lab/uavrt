# How to file a test

Started 2026-12-06. Applies to new tests; older data folders keep their names, because reports and
scripts point at them.

## In OneDrive: the raw data

One folder per test day in `FLIGHT_TESTING_DATA/`, named `YYYY-MM-DD-Place_or_Purpose`. When a day
holds more than one test, use numbered subfolders (`01-Morning_Endurance`, `02-Detection_Threshold`).
Inside, use these names, and only the ones that apply:

| Folder or file | What goes in it |
|---|---|
| `README.md` | Written on the day, briefly: purpose, setup, who was there, weather, what went wrong. The template is below. |
| `PX4_LOGS/` | The Cube's `.ulg` logs for the flights |
| `PI_LOGS/` | The Pi's controller log (`MavlinkTagController.log*`, the main one, with the clock-sync line) and the `Logs-Detectors-*` session folders |
| `CONTROLLER_LOGS/` | From the ground controller: TagTracker's pulse logs (`Pulse-*.csv`) and telemetry (`.tlog`) |
| `CAPTURES/` | Raw receiver recordings made off the drone (Mac or bench), with their console output and capture log |
| `PHOTOS/` | Setup and wiring photos, instrument screens |
| `TimeLogs.xlsx` or `TEST_NOTES.txt` | The step log: times and settings, as written during the test |
| `ANALYSIS/`, `REPORT/` | Scripts and outputs made afterwards |

Earlier folders use `DRONE_LOGS` / `DRONE LOGS` for `PI_LOGS`, and `HERELINK_LOGS` / `CONTROLLER LOGS`
for `CONTROLLER_LOGS`. Read them as the same thing.

## In the hub: the record

A folder in `testing/` named `YYYY-MM-DD-short-name` with:
- a `README.md` that opens with the result in one or two sentences, then the setup, the data folder,
  and the method;
- small derived data (CSV, JSON), the scripts that made it, and the report PDF if there is one;
- a row added to `testing/INDEX.md`.

For flights, run the flight-health check (`testing/flight-health/README.md`). Enter any repair or
change to the aircraft in `testing/flight-health/events.csv`.

## README template for a test day

```
# <What was tested>, <date>, <place>

Purpose: <the question this test answers>
People: <who flew, who ran the ground station>
Aircraft configuration: <receiver, antenna and coax, power, anything changed since the last test>
Software flown (from tools/components_status.sh --pi, and the controller's About screen):
  MavlinkTagController2 <commit>   uavrt_detection <commit>   TagTracker <version or commit>
Weather: <wind, temperature>
Steps: <or "see TimeLogs.xlsx">
What went wrong or was unusual:
```

The software line matters most: it is what lets a result be tied to the code that produced it, and
what keeps `versions.yaml` honest.
