# Bench tests with the Tabor generator, 2026-11-27

Three tests on the bench, in the order run. The generator is the Tabor LS3081P, a signal generator
here pulsed in a pattern (15 ms on, 985 ms off) at 160.1725 MHz to stand in for a tag. The pads are
the measured attenuators in `../2026-11-26-attenuator-pads/`.

| File | Test |
|---|---|
| `README_leakage_results.md` | **Leakage.** How much generator signal reaches the receiver around the pads instead of through them, measured with a Mac-driven HF+ (`cap.sh`). Diagram: `leakage_test_setup.png` (`.svg` source). |
| `README_level_check.md` | **Cabled level check.** Generator through the pads straight into the receiver, to confirm the calibrated levels. |
| `README_threshold_results.md` | **Detection threshold.** The drone on the bench, motors off, the generator radiating from a stub antenna 10 m away, stepped down 1 dB at a time for the HF+ and the Mini. Results in `threshold_results.csv` and `threshold_detection.png`; the step log is `TimeLogs.xlsx`. |

`cap.sh` is the capture script for the Mac (finds which receiver is plugged in and records with the
drone's settings). `threshold_analysis.py` produced the threshold results. It reads the drone and
ground-station logs, which stay in the data folder
(`FLIGHT_TESTING_DATA/2026-11-27-Bench_Leakage_and_Levels/`, with the IQ captures of the first two
tests); run it from the `03_DETECTION_THRESHOLD` folder there (renamed from `DRONE_SIGNAL_DETECTION-EVENING` on 2026-11-30, when the data folder was sorted into subfolders; see `DATA_FOLDER_INDEX.md`). The report `Bench_RF_Test_Report_2026-11-27.pdf` summarises all three tests.
