---
description: "Task 2-1: a high-fidelity tag and receiver simulator in MavlinkTagController2, calibrated to the bench and flight measurements. Long-running development session; design first, then phases."
model: opus
effort: high
---

Read first:
- `docs/WRITING_RULES.md`;
- `docs/TASK_COMMS.md`, including "Decisions already made";
- `CLAUDE.md`, especially the rules on both SDR chains and both antenna types;
- `docs/SOFTWARE_CONTEXT.md`, sections 3–5.

## What this is

MavlinkTagController2 already has a simulator: `simulator/iq_simulator.py`. It stands in for the SDR,
publishing IQ on ZeroMQ in the Airspy HF+ wire format, so the real decimator and detector run
downstream unchanged. `--simulator` on the controller starts it, and `tools/sim_rig.sh` runs it with
PX4 SITL in the Parallels VM and TagTracker on the Mac.

It is good for exercising software. It is not faithful enough to answer questions about performance:
- signals are set as SNR, not as power in dBm;
- the noise is one flat number;
- tags pulse at a fixed interval;
- range is free-space loss only;
- the receiver is ideal.

This session builds a simulator whose answers can be trusted for:
1. detector settings and algorithm work, scored by probability of detection and false-alarm rate;
2. range predictions for field planning, such as Ponui in March 2027;
3. testing TagTracker against realistic tags.

Every model it adds is calibrated to something measured on this aircraft or these tags, and
checked against that measurement before it is relied on.

This is a long-running development session, not a one-shot task. Work in phases. Each phase ends
with a validation against real data, a commit and an entry in `docs/TASK_COMMS.md`.

## Ground rules

- **Repository.** MavlinkTagController2 is Don Gagne's repository; he is an unpaid volunteer
  collaborator. Work on a branch in Michael's fork (the `fork` remote, `mwshafer/MavlinkTagController2`)
  and hand Don pull requests, never direct pushes.
- **Keep what works.** The existing presets, command-line options, `--simulator` behaviour and
  `tools/sim_rig.sh` must keep working. Extend; don't replace.
- **Leave the detector alone.** Don't change `uavrt_detection` or any `codegen/` output. The
  simulator feeds the real detector; it does not stand in for it.
- **Both receivers and both antenna types are first-class** (CLAUDE.md rules 1 and 2): the Airspy
  HF+ and Mini, the hanging omni and the directional Yagi.
- **Units.** All signal levels in dBm at the receiver input and noise in dBm/Hz. Convert to each
  receiver's sample units with the bench calibration (below), so a simulated recording reads like
  a real one.
- **Stochastic and deterministic modes.** Every stochastic element takes a seed. Add a
  faster-than-real-time batch mode that writes the ground truth (every transmitted pulse, its
  received power, the noise) beside the output, so detections can be scored automatically.
- **Tests.** Add tests in `simulator/tests/` for each model, including the validation checks below.

## What "high fidelity" means here: the models, with the data to calibrate each

Paths are in the hub (`~/Developer/uavrt`) unless marked `FLIGHT_TESTING_DATA`, which is
`~/Library/CloudStorage/OneDrive-NorthernArizonaUniversity/FLIGHT_TESTING_DATA/`.

1. **Receiver calibration and own noise.** Convert dBm and dBm/Hz into each receiver's sample units:
   dBm = 10·log10(mean power per Hz, in the receiver's units) − k.
   - Airspy Mini at gain 21: k = 59.857, own noise −167.6 dBm/Hz.
   - Airspy HF+: k = 24.112, own noise −166.8 dBm/Hz.
   - Both processing chains have unity gain.
   - Source: `hardware/noise-reduction/data/bench_calibration.json`,
     `hardware/noise-reduction/tests/2026-11-18-bench-mini-vs-hf/README.md`.

2. **Receiver impairments,** each switchable:
   - **The Mini spreads a strong signal across the channel.** Its noise near a tone rose +0.5,
     +4.9 and +14.2 dB at −110, −100 and −90 dBm, and +8 dB across the whole channel at −90. The HF+
     showed none. Model it as a level-dependent skirt and raised floor; the measured spectra are in
     `FLIGHT_TESTING_DATA/2026-11-18-Office_HF_v_Mini_Testing/REPORT_MINI_VS_HF/data_1118.json`.
   - **The Mini's channel sample rate is about 0.1 % low** (about 3746 samples/s against 3750,
     measured from a 1 s generator period on 2026-11-27).
   - **Both receivers read about 0.6 ppm low in frequency.**
   - **A weak steady signal near 160.1708 MHz,** at about −145 dBm, was seen on the bench. Its
     source is unknown; make it optional.
   - **USB and packet dropouts:** the existing drop and gap options.

3. **The Mini path.** Today the simulator only speaks the HF+ wire format. Add the Mini's: either
   3 MS/s IQ into the real `csdr`/`airspy_channelize` chain, or channelized UDP at 3750 S/s. Find
   which is feasible in the VM and say so.

4. **Noise at the antenna.** Receiver own noise plus external noise, with a ground, motors-off
   level and an in-flight level.
   - **This aircraft now** (HF+, choke, 15 ft coax): −167.3 dBm/Hz on the ground; about −163.5 in
     flight.
   - **Ponui 2025:** about −162 on the ground; −145 in flight.
   - **Rise and fall with the motors:** follow the motor command or flight phase. Per-second noise
     and PX4 motor timelines are in `hardware/noise-reduction/data/flight_timelines.csv` and
     `px4_timelines.csv`.
   - **Make it configurable per site,** so Ponui scenarios can use Ponui-like values.

5. **Tags: Wildtech Chick Timer kiwi transmitters.** Full detail in `docs/tags/kiwi-chick-timer-tags.md`.
   - **Pulse width** 17 ms.
   - **Intervals** drawn per pulse from Stephen's sets, which have 11 values each:
     - not nesting: 2000–2140 ms;
     - nesting: 1250–1390 ms;
     - mortality: 750–890 ms.
   - **The 10-minute data burst:** a pause, then 8 × (m beeps, pause, n beeps, 5 slow beeps), with
     the fast beeps at the next mode's speed. Mode changes, including switch-on in nesting mode.
   - **Several tags at once,** at different frequencies.
   - **Carrier offset and slow drift.**
   - **Transmitted power** as a parameter in dBm (EIRP). It is not yet measured for these tags;
     leave a clear hook for a value from a later substitution test.

6. **Propagation and geometry.**
   - **Path loss:** two-ray ground reflection, since tags sit near the ground and the drone flies
     at 30–120 m, with free space as an option.
   - **Optional extra loss** for vegetation and terrain.
   - **Antennas:**
     - the hanging PHW150C whip, a vertical end-fed half-wave about 4.6 m below the drone;
     - the existing directional pattern for the Yagi;
     - yaw-dependent shadowing by the airframe, flat until measured.
   - **Vehicle pose** from PX4 SITL: the simulator already subscribes to pose over ZeroMQ. Extend
     it; don't duplicate it.

7. **The over-the-air bench, as a calibration scenario.** Reproduce the 2026-11-27 threshold test:
   - 15 ms pulses every 1.0 s;
   - path loss from generator to receiver input of 136.5 dB (HF+) and 135.3 dB (Mini);
   - generator stepped from +15 to −5 dBm;
   - noise as measured that evening: about −163.5 dBm/Hz (HF+) and −162 (Mini).

   Source: `hardware/noise-reduction/tests/2026-11-27-bench-leakage-threshold/`.

## How to know it is right: the validation checks

Each must pass, with the tolerance stated in the test, before the model it covers is used for
answers.

- **V1, levels.** A simulated tone at a set dBm reads back within 0.2 dB on each receiver's chain.
  Noise on a simulated 50 Ω load reads the receiver's own noise within 0.3 dB.
- **V2, detection threshold.** Run scenario 7 through the real detector and compare with
  `threshold_results.csv` in that folder:
  - detections start at about 26–27 dB-Hz (pulse power over noise density);
  - every pulse is detected from about 31 dB-Hz;
  - none below about 25 dB-Hz;
  - the detector's reported SNR equals pulse/noise − 19.6 dB.
- **V3, Mini strong signal.** Simulated Mini spectra at −110, −100 and −90 dBm reproduce the
  measured skirt and floor rise within 1–2 dB. The HF+ shows none.
- **V4, tag timing.** The detector run on simulated Chick Timer tags, with the 2025 settings
  (`tp` 20 ms, `tip` 2.0 and 1.333 s, `tipu` 60 ms, `tipj` 20 ms), reproduces the 2025 Ponui
  pulse-log behaviour. Read the logs with `tools/pulse_intervals.py`. In particular, no confirmed
  group's two intervals differ by more than about 61 ms. This also tests whether the detector's
  timing model is what `docs/tags/kiwi-chick-timer-tags.md` infers.
- **V5, flight noise.** Simulated recordings of the 2026-11-14 flights read the measured per-second
  noise timelines, with the same method (`tools/noise_floor.py`), within 1 dB.

## Phases

0. **Design and plan, no code.** Read the existing simulator, its tests, the controller's
   `--simulator` path, `tools/sim_rig.sh`, `tools/replay_iq_udp.py` and the data above. Write
   `simulator/DESIGN_HIFI.md` covering:
   - the architecture: modules, and where each model lives;
   - how the Mini path will be fed;
   - the configuration format: scenario files, presets mapped onto it;
   - the batch-mode ground-truth format;
   - which validation checks each phase closes.

   Report it in `docs/TASK_COMMS.md`, with any questions for Michael, and stop for his review.
1. **Calibrated levels, noise and tags** (models 1, 4, 5); V1, V2, V4.
2. **Receiver impairments and the Mini path** (models 2, 3); V3.
3. **Propagation, antennas and flight** (models 6, 4 in flight); V5. Then a range-prediction
   scenario for Ponui.
4. **The batch harness.** Monte Carlo runs over signal level and settings. Output probability of
   detection against pulse power over noise density, and false alarms per hour. First use: compare
   the 2025 TagTracker settings with the March recommendations in `docs/trips/2027-03-ponui.md`.

## Open questions to raise rather than guess

- **Whether a timing model this detailed belongs in Don's repository or a separate one.** Ask
  Michael before opening the first pull request.
- **The tags' transmitted power.** Unknown until it is measured.
- **The Mini path in the VM.** Whether the `airspy_channelize` chain can run there, or only on the Pi.
