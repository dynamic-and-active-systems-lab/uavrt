# Preflight checks

Started 2026-11-20 in `aircraft/NAU_VHF_DRONE.md`; moved here 2026-12-06. Add to it as problems turn up, with
the reason and the date. Also before a test series: `tools/components_status.sh --pi`, and record the
commits in the test day's README (`testing/DATA_CONVENTIONS.md`).

- All four SIYI air unit antennas fitted and seated (`aircraft/siyi-link-debug-2026-11-20.md`).
- After any work on the arms or motors: each motor square to its arm (angle gauge on the motor
  bell or mount), and the paint-pen witness marks across the arm clamps (once added) still lined up. A few degrees
  of tilt about the arm axis shows up as a motor imbalance in the flight-health report.
- For noise tests: keep the detector recording about 30 s after landing, and leave the antenna
  alone during that time (`testing/noise-reduction/report/`, planned tests).
