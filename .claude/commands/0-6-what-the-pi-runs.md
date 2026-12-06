---
description: "Task 0-6: record which software the drone's Pi actually runs, compare it with the Mac and GitHub, and prepare the uavrt_detection remove-ros2 decision. Run when the Pi is on the network."
model: opus
effort: high
---

Read first:
- `docs/WRITING_RULES.md`;
- `docs/TASK_COMMS.md`, including "Decisions already made";
- `CLAUDE.md`, the standing rule "check the components before a test series".

## Why

The software that flies on the Pi has drifted from the copies on the Mac, and nothing records which
commit flew. Until 2026-12-06 the Mac's MavlinkTagController2 was 77 commits behind Don's main, yet
the Pi's logs show features from tunnel protocol version 9 or later. So no one knows exactly what ran
in the November tests. This task finds out and records it. The decision on uavrt_detection's
`remove-ros2` branch waits on that answer.

## Before starting

- **The Pi must be powered and on the same network as the Mac.** Its reserved address on the field
  router is `192.168.0.100`, user `pi` (see `aircraft/NAU_VHF_DRONE.md`, "Companion computer").
- **`ssh pi@192.168.0.100 true` must return with no password prompt.** A password prompt hangs a
  Claude Code session. If it prompts, stop and tell Michael how to install a key; don't type passwords.

## What to do

1. **Run `tools/components_status.sh --pi`** and keep the output.
2. **For each clone in the Pi's `~/repos`, record:**
   - the commit, the branch, and whether the working tree has local changes (`git status --short`);
   - whether the built binary is newer than the last commit. Compare the modification time of
     `build/` executables with the commit date. A Pi that was pulled but not rebuilt runs something
     else.

   In particular, MavlinkTagController2 and uavrt_detection (and airspy_channelize and csdr-uavrt
   if present).
3. **Read the tunnel-protocol commit the Pi's MavlinkTagController2 pins** (`GIT_TAG` under
   `NAME TunnelProtocol` in its `CMakeLists.txt`). Compare it with TagTracker's
   (`custom/CMakeLists.txt`) on the Mac, and with the TagTracker build on the controller if Michael
   can read its version. A mismatch means the controller and the drone disagree about the message
   format.
4. **uavrt_detection: which branch does the Pi build from?** On the Mac, `remove-ros2` (`766a385`,
   ROS2 removed, codegen regenerated) is 2 commits ahead of `main`. `versions.yaml` says "merge to main
   pending flight test".
   - **If the Pi runs `remove-ros2`'s commit,** the November flights were that flight test. Say so,
     and prepare (don't push) the merge to `main` for Michael.
   - **If it runs something else,** describe the difference and recommend what to do.
5. **Record it:**
   - add a "Software flown" line to each November test README in `testing/` that it applies to
     (format in `testing/DATA_CONVENTIONS.md`);
   - update `versions.yaml` only for components whose combination actually worked in a test, noting
     the date and test;
   - append a `docs/TASK_COMMS.md` entry with the table of Pi, Mac and GitHub commits per component.
6. **Don't pull, rebuild or change anything on the Pi** without asking Michael first. This task is a
   survey. If the Pi is behind and should be updated, say exactly which commands would do it, and
   what must match on the controller (TagTracker's protocol version) before it flies.
