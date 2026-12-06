# Flight health

A short diagnostics check run on every set of drone flight logs, so problems that build slowly
(a motor working harder, rising vibration, a supply that sags) are caught before they cause a failure.
Started 2026-11-30, after a motor imbalance and the Pi's under-voltage had both been in the logs for
two weeks before anyone looked.

## How to run it

From the hub root:

```
python3 tools/analysis/flight_health.py ingest <PX4 .ulg files or folders> [<.tlog files or folders>] --pi <Pi log folder> --note "<what the flights were>"
python3 tools/analysis/flight_health.py report --since <first day of the new flights> --out testing/flight-health/reports/<date>.md
```

- **ingest** reads each log and adds or replaces one row per armed segment (arm to disarm, over 30 s)
  in `history.csv`. Run it once per log; a large `.ulg` takes about a minute.
- **report** compares the flights in the date range with every earlier flight in the history, the
  *baseline*, and writes the flags and a table.

**Sources.** Use the Cube's `.ulg` where there is one: it has everything at full rate. A ground-station
`.tlog` (QGroundControl or TagTracker telemetry) works too, at 1–4 Hz and with fewer fields. It has the
throttle, the motor PWM, battery, vibration, GPS and warnings; the Cube 5 V only if `POWER_STATUS` was
sent. Its clock is the ground station's. The Pi's controller logs (`MavlinkTagController.log*`) add
under-voltage events and CPU temperature, matched to flights by UTC. They need the log that contains the
Pi's `CLOCK_SYNC` line, which is the main controller log, not the per-session copies.

PX4 logs are archived in `FLIGHT_TESTING_DATA/2026-11-29-PX4_LOG_ARCHIVE/` (the folder name carries
the date of the last copy). Each test-day folder in `FLIGHT_TESTING_DATA` usually has its own copies,
with the Pi's logs and the controller's `.tlog`s.

## What it measures

| Column | Meaning |
|---|---|
| `hover_thrust` | PX4's own estimate of the collective thrust command for hover (0–1), median over steady hover: vertical speed under 0.2 m/s, more than 3 m up, away from the first and last 20 s. From a `.tlog`, the throttle in `VFR_HUD`. |
| `hover_thrust_23v` | The same at a battery of 23.0 V, using PX4's thrust model (`THR_MDL_FAC`) and thrust ∝ voltage². Approximate. Use it to compare flights on different battery levels. |
| `motor1`–`motor4` | Median motor command in hover. Motor *n* is PX4 rotor *n*−1 in the geometry (`CA_ROTOR*`). |
| `yaw_split` | Mean of the counter-clockwise motors minus the clockwise ones. A steady value means a steady twist the controller is correcting: tilted motors, a prop problem or ESC mismatch. |
| `pitch_split`, `roll_split` | Front minus back, and right minus left. A steady value means the centre of mass is off-centre, or one motor or prop is weak. |
| `motor_p99_hover` | 99th percentile of the busiest motor in hover. Headroom left for wind and manoeuvres. |
| `accel_vib_*`, `gyro_vib_p95`, `*_clip` | PX4's vibration metrics in hover, and accelerometer and gyro clipping counts over the whole flight. |
| `cube_5v_*` | The Cube's 5 V input. |
| `imu_temp_max`, `baro_temp_max` | Cube sensor temperatures. |
| `gps_sats_med`, `gps_eph_p95` | GPS satellites used and horizontal accuracy. |
| `mah_per_min_hover` | Charge used per minute of hover. Battery health and weight. |
| `failsafe_s`, `rc_lost_s`, `gcs_lost_s` | Seconds with a failsafe active, the RC link lost, the ground-station link lost. |
| `warnings`, `warning_text` | PX4 messages at warning level or worse, between arming and disarming. |
| `pi_uv_events`, `pi_cpu_max`, `pi_note` | Pi under-voltage events and highest CPU temperature during the flight; whether its log stopped before disarm, and whether a thermal limit bit was set. |
| `config` | Short hash of the parameters that change how the numbers read (motor outputs and geometry, battery source and scaling, thrust model). The values are in `configs.json`. The report notes any change from the previous flight. |
| `note` | What the flights were, given at ingest. |

## Limits

First guesses, 2026-11-30, in `LIM` at the top of `tools/analysis/flight_health.py`. Tighten them as the history grows.

| Check | WARN | ALERT |
|---|---|---|
| Motor balance (yaw, pitch or roll split) | ≥ 0.08 | ≥ 0.15 |
| Busiest motor in hover (99th percentile) | ≥ 0.75 | ≥ 0.85 |
| Hover thrust at 23 V | ≥ 0.60, or ≥ 0.05 above baseline | |
| Vibration (95th percentile) | ≥ 1.5 × baseline | |
| Accelerometer clipping | any | |
| Cube 5 V | < 4.90 V | |
| Cube IMU temperature | ≥ 65 °C | |
| GPS | < 10 satellites, or accuracy ≥ 2 m | |
| Charge per minute of hover | ≥ 10 % above baseline | |
| Failsafe, RC link lost | | any |
| Ground-station link lost | any | |
| Pi under-voltage, Pi log stopping before disarm, PX4 losing the Pi | | any |
| Pi CPU | ≥ 70 °C | |

## Changes to the aircraft

Record every repair, adjustment or reconfiguration in `events.csv`: the date, what changed and the
effect you expect. The report lists the changes made since the last baseline flight, so the next
flights confirm (or not) that each fix worked.

## Reports

`reports/<date>.md`, one per test day. Put the flags at the top of that day's test report as well.

## History so far

- **2026-11-14, Rail-X Ranch Road** (7 flights): motor imbalance in yaw of +0.16 to +0.20 on every
  flight. Failsafe with the RC link lost on four of them (1–12 s), which is the SIYI link dropout
  recorded in `fieldwork/field-notes.md`.
- **2026-11-29, Tucson endurance** (2 flights): yaw imbalance up to +0.24. Pi under-voltage (11 events),
  then the Pi stopped 14.8 min into the 28-minute flight, and PX4 reported losing it. The Cube was
  normal throughout. See that day's endurance test report.
- **2026-11-30, cause of the yaw imbalance found:** motor 3 tipped 3° and motor 4 tipped 2° about
  their arm axes, both turning the nose to port, so PX4 ran the counter-clockwise pair harder. The size
  matches the tilt. Being squared; the next flights should show the split below 0.08 (`events.csv`).
- **For comparison, Cumbria (November 2025)** read +0.02 to +0.04 in yaw. It is not in the history, since
  the motor outputs and battery source have been reconfigured since.
