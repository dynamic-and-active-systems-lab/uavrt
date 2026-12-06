# Bench tests with the Tabor signal generator, 27 November 2026

Report (start here): `Bench_RF_Test_Report_2026-11-27.pdf` / `.html`.

| Folder | What is in it |
|---|---|
| `SETUP/` | Setup diagram (`leakage_test_setup.svg`, `.png`); `cap.sh`, the Mac capture script (finds which Airspy is plugged in and records with the drone's settings); `log.txt`, the capture log, with each capture's time, command and note |
| `00_SCRIPT_CHECK/` | `00_test_mini`, `00_test_hf`: first runs of `cap.sh` on a 50 Ω load, to check the script and the Mac's receiver settings against the drone |
| `01_LEAKAGE/` | Captures `00_checkout_*` and `01`–`07`: how much generator signal reaches the receiver other than through the stub antenna. Results: `README_leakage_results.md` |
| `02_LEVEL_CHECK/` | Captures `L00`–`L08`: generator → RF attenuators → cable → HF+, to confirm the calibrated levels. Results: `README_level_check.md` |
| `03_DETECTION_THRESHOLD/` | Evening run with the drone on the bench (motors off): the generator pulsed through 79.5 dB of RF attenuators and the stub, 10 m from the drone's whip; HF+ then Mini. Drone logs (`DRONE_LOGS/`), ground-station pulse logs (`HERELINK_LOGS/`), the step log `TimeLogs.xlsx`, `threshold_analysis.py`, `threshold_results.csv`, `README_threshold_results.md` |
| `REPORT/` | Figures for the report and `make_report_figures.py`, which draws them; the stub antenna's NanoVNA sweep (`stub_antenna_2026-11-27.s1p`) |

Captures are float32 IQ (`.raw`) from the Airspy HF+ (or Mini) at the drone's settings, with the
receiver's console output beside each (`.console.txt`). The paths in `SETUP/log.txt` are from before
the folder was tidied on 30 November 2026; the files are now in the subfolders above.
Archived in the hub repo: `testing/2026-11-27-bench-leakage-threshold/` (until 2026-12-06: `hardware/noise-reduction/tests/…`).
