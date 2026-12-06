# Tests

Every bench and flight test, newest first. Each has a folder here with the write-up, small derived
data and the scripts. Raw data (IQ recordings, logs, photos) stays in OneDrive,
`FLIGHT_TESTING_DATA/<folder>`, as given in the last column. Conventions for new tests:
`DATA_CONVENTIONS.md`.

| Date | Folder | What it tested | Result in one line | Raw data (`FLIGHT_TESTING_DATA/`) |
|---|---|---|---|---|
| 2026-11-29 | `2026-11-29-tucson-endurance/` | Hover endurance on one battery; system health | 28.4 min hover; the Pi lost its 5 V supply about 15 min in (PM12S-4A OUT-2), not heat | `2026-11-29-Tucson_Testing/01-Morning_Endurance_Testing/` |
| 2026-11-27 | `2026-11-27-bench-leakage-threshold/` | Leakage around the RF attenuators; cabled level check; the drone's detection threshold, HF+ and Mini, over the air at 10 m | Detections start at 26–27 dB-Hz and every pulse is caught from 31 dB-Hz, on both receivers; the Mini gave 9 false detections | `2026-11-27-Bench_Leakage_and_Levels/` |
| 2026-11-26 | `2026-11-26-attenuator-pads/` | NanoVNA measurement of the 10, 20, 30 and 30 dB RF attenuators | Each 0.1–0.2 dB under nominal and flat 140–180 MHz; stacks add up | In the hub folder (from the NanoVNA inbox, `scratch/cable-vna-measurements/`) |
| 2026-11-18 | `2026-11-18-bench-mini-vs-hf/` | Mini and HF+ against a signal generator, cabled: own noise, calibration, strong signals | Mini's own noise 0.8 dB lower; a −90 dBm tone raises the Mini's noise 14 dB near it, the HF+ not at all. Report for Don: `Mini_vs_HF_Bench_Tests_2026-11.pdf` | `2026-11-18-Office_HF_v_Mini_Testing/` |
| 2026-11-17 | `2026-11-17-vna-cables/` | NanoVNA loss and match of the 15 ft coax, the choke, the bench cable | Bench path 0.6 dB at 160 MHz | In the hub folder |
| 2026-11-14 | `2026-11-14-flights-rail-x-ranch/` | Background noise in flight with and without the choke and coax extension (HF+) | −163.5 dBm/Hz in flight with the choke and 15 ft coax, 3.3 dB above the receiver's own noise | `2026-11-14-Rail-X_Ranch_Road/` |
| 2025-11-24 | `2025-11-24-cumbria-mini-choke/` | Cumbria fieldwork: the Mini inside the shield with the choke | About −158 dBm/Hz in steady flight | `2025-11-24-Cumbria-Day8-Mon/` |
| 2025-10-17 | `2025-10-17-antenna-tuning/` | The PHW150C whip untrimmed against trimmed to 160 MHz, two flights | Trimmed: 9.4 dB less noise in flight, tag about 8 dB stronger | `2025-10-17-Track_and_Field_Range_173MHz_Flights/` |
| 2025-03 | `2025-03-ponui-usb-ferrites/` | Ponui fieldwork: snap-on ferrites on the Mini's USB cable, and every flight of the trip | Ferrites: −10.5 dB in flight, −17 to −20 dB motors off | `2025-03-16-Ponui-Day1-Sun/`, `2025-03-17-Ponui-Day2-Mon/`, `2025-03-18-Ponui-Day3-Tues/`, `2025-03-23-Ponui-Day8-Sun/` |

**Running records built from these tests:**
- `noise-reduction/`: the receiver-noise study, with its report (PDF and interactive HTML).
- `flight-health/`: per-flight diagnostics from every PX4 log, with a history, aircraft changes
  (`events.csv`) and a report per test day.

PX4 logs are also archived together in `FLIGHT_TESTING_DATA/2026-11-29-PX4_LOG_ARCHIVE/`. The
folder name carries the date of the last copy.
