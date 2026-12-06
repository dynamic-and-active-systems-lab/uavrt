# Receiver noise reduction

The record of how the noise reaching the tracking drone's receiver was measured and reduced, from
the Ponui fieldwork in March 2025 to now. Started 2026-11-19.

**Where it stands (draft 0.2, 2026-11-19):** in steady flight the noise at the receiver input fell
from −135.0 dBm/Hz on Ponui Day 2 (March 2025) to −163.5 dBm/Hz on 2026-11-14, 28.5 dB in four
stages. The largest single step, and the only one-change comparison, was two snap-on ferrites on the
Mini's USB cable: −10.4 dB in flight. The noise now sits 3.3 dB above the receiver's own internal
noise, against 32.6 dB at the start of Ponui. Details, methods and caveats are in the report.

## Contents

| Path | What it is |
|---|---|
| `report/noise_report.pdf` | The report. Source `noise_report.tex`; figures from `make_figures.py`. |
| `report/uavrt-noise-reduction.html` | The same report as an interactive page. Self-contained; open in a browser. |
| `../<date>-<name>/` | One folder per test: what was done, the results, and notes written at the time. |
| `data/` | Small derived data the report is built from: noise floors per second, spectra, calibration, VNA traces. |

Tests so far:

| Folder | Test |
|---|---|
| `../2026-11-14-flights-rail-x-ranch/` | Seven flights, five with radio data: choke and coax-extension configurations, no tag out. |
| `../2026-11-17-vna-cables/` | NanoVNA loss and match of the 15 ft RG-316, the choke, and the bench cable. Includes the S2P files. |
| `../2026-11-18-bench-mini-vs-hf/` | Signal-generator calibration of the Airspy Mini and HF+: noise figure, units, strong-signal behaviour. |
| `../2025-11-24-cumbria-mini-choke/` | Cumbria fieldwork, last two flights: Mini inside the shield with the choke. |
| `../2026-11-26-attenuator-pads/` | NanoVNA measurements of the 10, 20 and two 30 dB pads for the signal-generator field tests, and the stack values to use. |
| `../2026-11-27-bench-leakage-threshold/` | Bench work with the Tabor generator: leakage around the pads, the cabled level check, and the drone's detection threshold for the HF+ and the Mini at 10 m (detections start at about 27 dB-Hz pulse power over noise density, every pulse at 31 dB-Hz). |
| `../2025-10-17-antenna-tuning/` | Two flights minutes apart, untrimmed whip then whip trimmed to 160 MHz: 9.4 dB less noise in flight with the trimmed whip. |
| `../2025-03-ponui-usb-ferrites/` | Ponui Day 2 (no USB ferrites) against the later Ponui flights (with them): −10.5 dB in flight, −17 to −20 dB motors off. Also every flight of the trip from the pulse logs, and the cabin captures. |

The Ponui reference flights in the report (2025-03-22 UTC) are read directly from their recordings.

## Configuration history

From Michael, 2026-11-19. Each change below happened between field trips, so no single step has a
same-day A/B comparison yet.

| When | Receiver and where it sits | Antenna side | Aircraft | In flight, dBm/Hz |
|---|---|---|---|---|
| Mar 2025, up to Ponui Day 2 (Mon 17) | Airspy Mini outside the shield, on a USB extension from a USB bulkhead not deliberately bonded to the shield (it may have touched it); no ferrites on the extension | 15 ft RG-316, no choke; PHW150C with its whip untrimmed (resonant near 144 MHz) | Castle BEC; no ferrites | −135.0 |
| Mar 2025, Ponui from Day 3 (Tue 18) | The same, with two snap-on ferrites on the USB extension (two passes and three passes), fitted after cabin tests on Tue 18 | The same | The same | −145.4 |
| Nov 2025, Cumbria | Mini inside the shield on the Pi; SMA bulkhead with the back shell bonded to the shield | Choke at the bulkhead (from the second day), 15 ft RG-316, PHW150C trimmed to about 173 MHz | Castle BEC; no ferrites | about −158 |
| Since Cumbria; measured Nov 2026 | Airspy HF+ outside the shield, through a bonded USB bulkhead | Choke, 15 ft RG-316, PHW150C trimmed to 160.45 MHz | PM12S-4A in place of the Castle BEC; ferrites F1–F9 and the rest of `../emi-design.md` | −163.5 |

The untrimmed whip at Ponui probably added noise: in a same-day A/B test on 2025-10-17 the untrimmed
whip read 9.4 dB more noise in flight than one trimmed to 160 MHz (`../2025-10-17-antenna-tuning/`).
The whip was trimmed before Cumbria, so the Ponui-to-Cumbria step includes it. The USB-ferrite step is
unaffected, since Day 2 and Days 3–8 used the same whip.

## Raw data

Recordings stay in OneDrive `FLIGHT_TESTING_DATA/`, too large for git:
`2025-03-16-Ponui-Day1-Sun`, `2025-03-17-Ponui-Day2-Mon`, `2025-10-17-Track_and_Field_Range_173MHz_Flights`, `2025-03-23-Ponui-Day8-Sun`, `2025-11-24-Cumbria-Day8-Mon`,
`2026-11-14-Rail-X_Ranch_Road`, `2026-11-18-Office_HF_v_Mini_Testing`.

## Rebuilding

From the hub root:

```bash
python3 tools/analysis/noise_report_data.py <folder containing the FLIGHT_TESTING_DATA test folders> .
cd testing/noise-reduction/report
python3 make_figures.py ../data figures
latexmk -pdf noise_report.tex
python3 build_page.py
```

`tools/analysis/noise_floor.py` and `tools/analysis/bench_calibration.py` are the measurement routines. `tools/analysis/pulse_log_noise.py`
reads the in-flight noise of any past flight from TagTracker's pulse logs, no IQ recording needed;
`tools/analysis/raw_capture_floor.py` reads airspy_rx raw captures.

## Related

- `../emi-design.md`: the ferrite and shielding design, with the reasoning for each change.
- `../NAU_VHF_DRONE.md`: the aircraft, including the ferrite table, which records measured effects as they arrive.
