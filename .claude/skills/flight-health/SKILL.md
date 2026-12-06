---
name: flight-health
description: Run the UAV-RT flight-health check whenever new drone flight logs arrive (PX4 .ulg, ground-station .tlog, or the Pi's MavlinkTagController logs), even when the logs were shared for another question. Updates the running history and reports flags against earlier flights.
---

# Flight health check

Any time new flight data from the drone turns up, run this check before or alongside whatever else
was asked. That includes PX4 `.ulg` logs from the Cube, `.tlog` telemetry from the ground station, and
the Pi's `MavlinkTagController.log*`. The point is to catch problems that build over weeks, which nobody
spots one flight at a time. Full procedure, column meanings and limits: `testing/flight-health/README.md`.

1. **Find the logs.**
   - The test-day folder in `FLIGHT_TESTING_DATA/<date>-<place>/` holds `PX4_LOGS/` or `*.ulg`,
     `CONTROLLER LOGS/` or `*.tlog`, and the Pi's logs (`HERELINK_LOGS/`, `DRONE_LOGS/`).
   - The PX4 archive is `FLIGHT_TESTING_DATA/*-PX4_LOG_ARCHIVE/`.
   - Prefer the `.ulg`. Add the `.tlog` only for flights with no `.ulg`.
2. **Ingest, one log per call** (a large `.ulg` takes about a minute). Use the main Pi controller log
   folder, the one with the `CLOCK_SYNC` line.
   `python3 tools/analysis/flight_health.py ingest <log> --pi <Pi log folder> --note "<site, purpose, configuration>"`
3. **Report:**
   `python3 tools/analysis/flight_health.py report --since <date> --out testing/flight-health/reports/<date>.md`
4. **Tell Michael** the ALERT and WARN lines first, in plain words, with what each means and the likely
   cause. Say whether each one is new or was already in the baseline, and whether it is growing.
   - Put the flags at the top of any test report written for that day.
   - Mention configuration-change notes, since they make comparisons across the change approximate.
5. **Record changes.** When Michael reports a repair or adjustment, add it to
   `testing/flight-health/events.csv` with the effect expected; the next report checks it.
6. **Commit** `history.csv`, `configs.json` and the report with the day's other work. Michael pushes.

Notes:
- **Hover thrust and motor numbers depend on the motor output mapping and battery settings.** Treat jumps
  that coincide with a configuration change with care.
- **Limits are first guesses** (`LIM` in `tools/analysis/flight_health.py`). Change them in one place, and say so
  in the commit.
- **If pyulog or pymavlink is missing,** install it first (`pip install pyulog pymavlink`).
