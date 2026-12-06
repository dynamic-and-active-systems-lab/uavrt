# Endurance flight and the Pi's under-voltage, 2026-11-29, Tucson

**One battery gave 28.4 minutes of hover at 41 m. The Raspberry Pi lost its 5 V supply about 15
minutes in and stopped; heat was ruled out.** The Pi was then on the Matek PM12S-4A's OUT-2; the
Cube, on OUT-1, held 5.04–5.09 V throughout. The report is `Endurance_Test_Report_2026-11-29.pdf`;
the interactive HTML is in the data folder.

- Data: `FLIGHT_TESTING_DATA/2026-11-29-Tucson_Testing/01-Morning_Endurance_Testing/` (PX4 logs,
  the Pi's controller logs, photos, and `ANALYSIS/`).
- Here: the report, Michael's `TEST_NOTES.txt`, `endurance_analysis.py` (makes the figures; run it
  from the data folder's `ANALYSIS/`), and `summary.json`.
- Follow-up:
  - The Pi goes back on the Castle 10 A BEC, and OUT-2 becomes a redundant supply for the Cube
    (`testing/flight-health/events.csv`).
  - The same logs showed the yaw imbalance later traced to two tilted motors
    (`aircraft/NAU_VHF_DRONE.md`, "Motor alignment").
