# Handoff: the field review app

Written 2026-12-17 by the planning session that ran the telemetry pairing pull request, for
the session that builds the field review app. Read this first, then `docs/WRITING_RULES.md`,
then `docs/FIELD_REVIEW.md` sections 1 to 6 and 9. Section 7 of that file is obsolete.

## 1. What was decided, and why

**The field review is a separate app, not part of TagTracker.** Don Gagne suggested it.
TagTracker is a small customization of QGroundControl, and a review screen with maps, a signal
surface and charts would be a large expansion of it. Every upstream QGroundControl merge also
breaks C++ work in TagTracker: since September master moved to Qt 6.12 and three tunnel
protocol versions.

**It is not added to TriTrack either.** TriTrack (`/Users/mws22/Developer/tritrack`) is
Michael's wildlife telemetry app for other users. Only Michael, and possibly Don, will use the
field review, so it would be a niche feature in an app other people use.

**It is not a fork of TriTrack.** A fork copies 123,000 lines of Dart, a server, accounts, sync
and a compass to get a map, and the two copies drift apart.

**It must run on a handheld in the field.** Swapping files onto a laptop and working with a
trackpad in the field is slow and miserable. The main device is the SIYI UniRC 7 Pro handheld
controller (Android 13, 1920×1200 touch screen), the same device that runs TagTracker, so no
file transfer between devices is needed. It must also run on iOS (Michael's phone) and macOS,
for logs copied there.

## 2. What the app is

- **Flutter**, the same stack as TriTrack: Android, iOS and macOS from one code base.
- **Lives in `uavrt_postflight/app/`.** Not a new repository. The Python reference sits beside
  it so the two are tested together (section 6).
- **Features:** `docs/FIELD_REVIEW.md` section 3: tag selection, flight track, selection by time,
  altitude and area, the strongest-signal position (the headline), the signal floor, bearing and
  contours. Section 9 holds Michael's earlier answers on scope.
- **It becomes the only post-flight tool.** Michael agreed on 2026-12-17: the MATLAB app and both
  pulse plotters (`matlab/`, `python/pulseplotter.py`) are retired once the app covers what they
  do, and will later be deleted. Before deleting them, the app needs KMZ export for Google Earth
  and the rotation bearing plot. `matlab/MONOPOLE_SCAN_MAPPING.m` is a separate antenna research
  script and stays.

## 3. The map: copy from TriTrack, never edit TriTrack

TriTrack's map code is about 17,000 lines in `lib/features/map` (offline tile download and
cache, basemaps, contour lines, geo math), already working offline on all three platforms. Copy
the files the app needs into `uavrt_postflight/app/`, rather than rewriting them, and cut them
loose from TriTrack's project and observation data and its state management, which several of
those files depend on.

- **Do not edit anything under `/Users/mws22/Developer/tritrack`.** Michael's instruction. Read
  only.
- Record in each copied file the TriTrack commit it came from. TriTrack was at `90967b6` on
  2026-12-17 and is under active daily development.
- TriTrack has no licence file; `uavrt_postflight` does. Ask Michael to confirm he is content to
  put the copied code under `uavrt_postflight`'s licence before the first copy is committed.

## 4. Getting the logs

**What TagTracker writes**, on Don's master since commit `6cdec8e58` (2026-11-28):

```
<save root>/TagTracker/Logs/TagTracker-Session-<yyyy-MM-dd-hh-mm-ss-zzz>/
    Pulse-<timestamp>.csv      one per Start Detection to Stop Detection
    Pulse-<timestamp>.json     sidecar: sidecar_version, pulse_log, start_utc, stop_utc,
                               vehicle_id, app_version, telemetry_file (null until copied)
    Rotation-<N>.csv           rotation logs, numbered per folder
    <date> <time>.tlog         the connection's telemetry file, copied in at disconnect
```

Folder and file timestamps are the controller's local time; sidecar times are UTC. On the SIYI
over its UDP radio link, one folder lasts one TagTracker session, not one battery: the vehicle is
not dropped when the drone powers off. `README.md` in TagTracker's master has the full
description.

**Where the save root is on Android.** QGroundControl's
`QGCStoragePermissionController.getSDCardPath` decides once, when TagTracker starts. If Android's
"All files access" (`MANAGE_EXTERNAL_STORAGE`, declared in TagTracker's manifest) is granted and
a removable drive is present, the root is that drive's top level, so the logs are in shared
storage at `<drive>/TagTracker/`. Otherwise they go to TagTracker's private
`Android/data/com.thegagnes.tagtracker/files/TagTracker/`, which no other app can read. Michael
will keep an SD card or a small USB drive in the controller (the manual says the 7 Pro has a TF
slot on its bottom edge; the product page disagrees; he is checking). Only one removable drive
should be in at a time, because TagTracker takes the first one Android lists.

**What the app does:**

- On Android: request the same "All files access", find sessions under the first removable
  drive's `TagTracker/Logs/` by the same rule, and also offer a folder picker for sessions copied
  elsewhere by hand (for example to `Downloads` with the SIYI's Files app).
- On iOS and macOS: the folder picker is the main way in (AirDrop, iCloud Drive, USB stick).
- On every platform: copy each opened session into the app's own storage, so a review survives
  the drive being pulled and stays available offline.

## 5. Things in the data that will bite

- **Several pulse log header variants exist in the wild.** `docs/FIELD_REVIEW.md` section 4 and
  `docs/SOFTWARE_CONTEXT.md` describe them; `uavrt_postflight/python/readpulsetable.py` reads them.
- **Logs from before tunnel protocol version 7 contain heartbeat rows** with `frequency_hz` 0,
  logged like pulses. `readpulsetable.py` does not filter them. Filter them in the app, and fix
  the Python reference to match (a bug fix, allowed).
- **Some logs carry infinite signal strength**, 70 rows of 1154 in the 2023 NAVHDA log. Guard
  against it in both languages, or the floor and the peak become infinite.
- **The Pi's clock cannot be trusted.** It has no battery and starts each boot from its last
  saved time (seen 12 days wrong). Pulse rows carry their own latitude, longitude and altitude,
  so the review needs no time alignment with the telemetry file. Do not add any.

## 6. The Python code is the reference, and it is frozen

`uavrt_postflight/python/`: `fieldreview.py` (entry point), `analysis.py` (primitives, including
the signal floor), `dem.py`, `validate_fieldreview.py` (checks against flights with known tag
positions), `test_fieldreview.py`. The methods and their maths are in
`uavrt_postflight/DOCS/fieldreview-prototype.pdf`.

- **Two decisions from Michael that are not up for revision.** The surface is linear
  interpolation between pulses, never a fitted curve, so the reported position is always a real
  pulse position. The signal floor is a mask, never a modified surface: the position and the
  bearing must be identical from 3 to 30 dB, and a test proves it.
- **The Python changes only to fix a bug in the maths, never to add a feature.**
- **The port is checked against the Python, not by eye.** The Python generates expected results
  from real pulse logs; the app's tests must match them. A Dart result that is not compared with
  the Python is not finished.
- **Before the Python is ever deleted**, its expected results must be saved as fixed test files
  inside the app's tests, so the app keeps its answer key.
- The validation flights (Cumbria 2025-11-21, Ponui 2025-03-20 and 2025-03-23) are in
  `FLIGHT_TESTING_DATA`, found through `$UAVRT_FLIGHT_DATA` or
  `~/Library/CloudStorage/OneDrive-NorthernArizonaUniversity/FLIGHT_TESTING_DATA`. Tag positions
  are in `validate_fieldreview.py`.
- Recent logs from the SIYI bench tests (2026-10-01 and 2026-10-12) are in
  `/Users/mws22/Developer/TAGTRACKER_LOGS`. They predate the `TagTracker-Session-` folder name
  but are otherwise the current format.

## 7. Suggested order

1. **Skeleton:** an app in `uavrt_postflight/app/` that builds for Android, iOS and macOS and
   shows TriTrack's offline satellite map. Install it on the SIYI (section 9).
2. **Sessions:** find or pick a session folder, copy it in, list its pulse logs and tags, and draw
   the flight track and the pulses.
3. **The surface, floor and strongest-signal position**, checked against Python-generated
   expected results.
4. **Bearing and contours.**
5. **KMZ export and the rotation bearing plot.** Then the old plotters can be retired.

## 8. What is dropped

- TagTracker branch `field-review` (on Michael's fork at `da0841040`) and its C++
  `Geodesy`/`PulseLog`. Not needed.
- Task briefs `/1-1`, `/1-2`, `/1-3`: written for a C++ port inside TagTracker. The questions they
  answer still apply; the code they describe does not.
- `docs/FIELD_REVIEW.md` section 7 (delivering it in TagTracker) and its Herelink parts. The
  Herelink runs Android 7.1, which current TagTracker builds cannot run on.

## 9. The SIYI, practically

- Install an APK from a USB drive: copy it on, plug it into the SIYI, open Files, tap the APK,
  choose Update. Its USB-C port is in video mode, so `adb` sees nothing over USB; wireless
  debugging works only if the SIYI joins another Wi-Fi network, which drops its link to the drone.
- Never uninstall TagTracker to fix an install conflict: that deletes its logs.
- End a bench connection with `sudo poweroff` on the Pi, not by cutting its power.
- More: "Bench testing on the real controller and drone" in `docs/TASK_COMMS.md`.

## 10. State of the rest, 2026-12-17

- **Telemetry pairing is merged** (pull request #133, Don's commit `6cdec8e58`). Michael's fork
  still has branches `telemetry-pairing` and `field-review`; both can be deleted.
- **`uavrt_postflight` `main` was two commits ahead of GitHub**: `e2c47a5` (the signal floor) and
  `4844f61` (its documentation), written by the previous planning session in September. They were
  pushed on 2026-12-18 and are now in the private repository `uavrt_postflight_old`. That day the
  repository was split: real tag and animal positions and real-flight figures were taken out, and
  the public `uavrt_postflight` started fresh at `2a44b98`, whose history holds no earlier commit.
- **Not for this session, but still open:** TagTracker builds on the Mac need Qt 6.12.0; the Pi's
  controller must be updated to the tunnel protocol TagTracker master pins (`66f6d24e`) before
  the next bench test; Don has not yet answered about the detection bars staying blank after
  TagTracker restarts mid-detection.

## 11. Working with Michael

- Follow `docs/WRITING_RULES.md` in every reply and document: lead with the answer, common words,
  whole sentences, no unexplained shorthand. One thing at a time; he does not want an essay per
  reply. Say "flight" or "pulse" rather than "recording", "telemetry" or "session" on their own.
- Do not be merely agreeable. He asks for an honest view and pushes back when one is wrong.
- `docs/TASK_COMMS.md` is how planning and Claude Code tasks talk; task briefs live in
  `.claude/commands/`.
- Commits: stage files by name, never `git add -A`. Do not push without asking. Through the
  mounted folder, git leaves lock files when deletion is not permitted; ask for delete permission
  on the hub folder before git work, and clear only stale locks.
