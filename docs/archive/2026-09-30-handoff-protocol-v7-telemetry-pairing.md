# Handoff: tunnel protocol v7 — Don's TagTracker on the SIYI, then `telemetry-pairing`

**From:** the hub session, 2026-09-30. **To:** the TagTracker/field-review session.
**You own all of this now — diagnosis follow-up, builds, deploys, Pi checks and testing.** Michael wants it
done in your window. Run the commands yourself where you can; where something needs his hands (plugging in
the SIYI, approving the USB-debugging prompt, powering the drone, a command on the Pi), tell him exactly what
to do and what to report back.

Private note in `_baseline/` (gitignored). Read it once, then work from the repos.

---

## Background

TagTracker on the SIYI handheld shows the controller indicator on the toolbar ribbon **red**
(`custom/src/ControllerIndicator.qml`: red when `controllerLostHeartbeat`). "No Tag" inside it only means no
tag is selected — unrelated.

**Diagnosis: protocol version mismatch.** Don bumped `TagTrackerTunnelProtocol` v1 → v7 during September.
Both repos now pin it via CPM (MTC2's git submodule was removed 2026-09-06, `3f15f80`) and the pins must match
exactly:

| | Pin | Version |
|---|---|---|
| MTC2 `origin/HEAD` — what the Pi now runs, if it restarted | `8f39f958` | **v7** |
| TagTracker `origin/master` `5a0f42a` (Don, 2026-09-25) | `8f39f958` | **v7** |
| APK currently on the SIYI — built 2026-09-24 21:48 MST from `telemetry-pairing` | `81ed30ac` | **v5** |

Evidence for the APK: `TagTracker/.cache/CPM/tunnelprotocol/` held a single checkout (`614c/`, v5, no
`COMMAND_ID_DETECTOR_HEARTBEAT`) and the APK's mtime predates Don's v7 commit.

Why a mismatch looks exactly like "no heartbeat": `CustomPlugin::_handleTunnelHeartbeat` returns *before*
clearing `_controllerLostHeartbeat` when `protocol_version != TUNNEL_PROTOCOL_VERSION`, after a one-time toast
("Controller protocol mismatch. TagTracker expects version 5; controller reports version 7."). Restarting
the app re-arms the toast.

What v7 changed: new `COMMAND_ID_DETECTOR_HEARTBEAT` (23) / `DetectorHeartbeat_t`; `PULSE` and
`PYTHON_PULSE` are never sent with `frequency_hz == 0` any more. `Heartbeat_t` is unchanged v5→v7.

## Repo state (TagTracker on Michael's Mac)

- `master` = `origin/master` = `5a0f42a` — **v7**. Currently checked out.
- `telemetry-pairing` — 4 commits, pushed to `lab`, based on `743c4bf` (**v5**).
- `field-review` — 1 commit, pushed to `lab`, based on `743c4bf` (**v5**). Trial merge onto master is clean.
- `custom/tunnel-protocol/` — untracked stray clone. Never commit it.

Existing build dir `build/Android`: Qt **6.11.1** (`~/Qt/6.11.1/android_arm64_v8a`), NDK 27.2, Ninja, Release,
signed (`QT_ANDROID_SIGN_APK=ON`). Package `com.thegagnes.tagtracker`. `adb` is at
`~/Library/Android/sdk/platform-tools/adb`.

---

## Phase 1 — Don's current TagTracker on the SIYI: prove heartbeats arrive

Goal: the ribbon goes **green** with Don's unmodified `master`. This isolates the protocol from Michael's
branch, so any later failure belongs to the branch.

1. Build `master`: `cmake --build build/Android` (re-runs configure; CPM should fetch the v7 pin). Confirm with
   `grep "define TUNNEL_PROTOCOL_VERSION" .cache/CPM/tunnelprotocol/*/TunnelProtocol.h` — there must now be a
   v7 checkout. If the incremental build fights after 71 upstream commits, configure fresh into a new build
   dir rather than debugging the old cache.
2. Deploy. Michael enables USB debugging on the SIYI (Settings → About → tap Build number 7× → Developer
   options → USB debugging), plugs it into the Mac, approves the prompt. Then `adb devices` and
   `adb install -r build/Android/android-build/TagTracker.apk`.
   - **`INSTALL_FAILED_UPDATE_INCOMPATIBLE`** means the installed copy was signed with a different key.
     Uninstalling **wipes TagTracker's data on the SIYI, logs included.** Stop, tell Michael, and get the logs
     off before uninstalling.
3. Michael powers the drone and connects. **Green → Phase 1 done.** Record what he saw.
4. **Still red with a v7 APK** — walk Michael through these on the Pi and read the output with him:
   ```bash
   pgrep -af MavlinkTagController2
   ps -o lstart= -p $(pgrep -f build/controller/MavlinkTagController2)
   ls -l ~/repos/MavlinkTagController2/build/controller/MavlinkTagController2
   grep -E "Waiting for autopilot|Found autopilot|Found gcs|Called before gcs|HEARTBEAT" ~/MavlinkTagController.log | tail -20
   ```
   - Process started before the binary's mtime → `make` never restarts the `@reboot` controller. Reboot the Pi.
   - Stuck at "Waiting for autopilot heartbeat…" → Pi not hearing the Pixhawk (TELEM2, 921600).
   - "Found autopilot" but no "Found gcs - sysid: 255" → **MTC2 sends no tunnel heartbeats until it hears a
     GCS HEARTBEAT, and accepts only sysid 255** (`controller/Connection.cpp`). On the new radio, check PX4
     `MAV_x_FORWARD` is On for the instance the SIYI air unit is plugged into — MTC2's setup README only
     covers `MAV_1`/TELEM2 — and that TagTracker's GCS system ID is 255. Don's hardware notes describe a
     Skydroid GR01; the SIYI path may never have been tested.
   - "Found gcs" + "HEARTBEAT sent" → Pi is fine; the problem is on the GCS side.

Do not start Phase 2 until Phase 1 is green.

## Phase 2 — `telemetry-pairing` on v7, tested on the SIYI

Goal (Michael's words): **make sure the telemetry writing is good.**

1. **Rebase `telemetry-pairing` onto `master`.** A read-only trial merge found **4 conflict hunks, each "both
   sides appended to the same list" — keep both sides:**
   - `custom/CMakeLists.txt` ×3 — source list (`TunnelProtocolText.*` vs `TelemetryPairing.*`), test source
     list (`TunnelProtocolTextTest.*` vs `TelemetryPairingTest.*`), `add_qgc_test` lines.
   - `custom/src/CustomPlugin.h` ×1 — `_sendLogLevel` / `_sendTunnelFrame` vs `_pairTelemetryForFolder`.
   - `CustomPlugin.cc` auto-merges textually, but master changed 132+/104− lines there. **Read the merged
     result**, particularly anywhere the branch's log-folder and sidecar code meets master's pulse and
     heartbeat handling.
2. **Protocol updates needed.** The branch has no references to `frequency_hz`, heartbeats or `COMMAND_ID`,
   so the expectation is *none* beyond the rebase — the v7 pin comes from master's `CMakeLists.txt`. Verify
   that rather than assume it: after the rebase, check every path by which a pulse reaches `CSVLogManager`
   and the sidecar, since v7 moved detector heartbeats off `frequency_hz == 0`. If anything in the branch
   counted, skipped or timestamped on those rows, fix it here.
3. **Unit tests:** build and run `TelemetryPairingTest` and `PulseLogFolderTest`, plus master's existing ones.
4. **Agree the pass criteria with Michael before the field test.** Propose at minimum:
   - one log folder per vehicle connection;
   - a JSON sidecar per pulse log;
   - the QGC telemetry file copied into the folder and named in each sidecar;
   - the original telemetry file left where QGC put it;
   - `TelemetryPairing::Result` correct for the normal case, the never-armed case (`NoTelemetry`) and the
     ambiguous case.
   Then ask what he would add.
5. **Build, deploy (same steps as Phase 1), field-test on the SIYI**, pull the resulting log folder off the
   device and check it against the criteria yourself — don't take "looks fine" from the screen.
6. **Push** to `lab/telemetry-pairing` needs `--force-with-lease` after a rebase. It's Michael's fork; ask first.

## After both phases

- Rebase `field-review` onto `master` (clean) before doing more work on it.
- **Ask Michael which handheld the field review targets.** Don's master now builds with Qt 6.11.1, min SDK 28
  (`.github/build-config.json`), and the Herelink CI workflow is gone. If the Herelink is Android 7.x, current
  TagTracker won't install on it. `docs/FIELD_REVIEW.md` §7 still says Qt 6.6.3 is load-bearing — it's stale.
- `docs/SOFTWARE_CONTEXT.md` still describes the tunnel protocol as a shared submodule at `af114d8`.
- Report the doc corrections to Michael at the end, with what you found. The hub session keeps the hub docs.
