# Bench detection threshold, drone on the bench, motors off (2026-11-27 evening, MST)

Setup: Tabor LS3081P, pattern 15 ms on / 985 ms off at 160.1725 MHz → pads 20+30A+30B (79.53 dB) → 88 cm coax →
stub antenna → 10 m → drone whip (tip down, in the PVC) → 15 ft coax + choke → receiver. Tag entry 160.172 MHz.
Drone powered, motors off. One ~90 s detection session per generator step (TimeLogs.xlsx). Setup diagram:
`leakage_test_setup.png`.

Analysis: `threshold_analysis.py` (writes `threshold_results.csv` and `threshold_detection.png`). It matches each Pi
session to its TimeLogs step and to its Herelink pulse CSV (by the pulse UTC times), measures the noise density and
the received pulse power from the detector's own IQ recording (unity-gain chain, so the bench calibration applies),
and counts confirmed pulses within 100 Hz of the generator's frequency.

![detections vs pulse power over noise density](threshold_detection.png)

## Results

Coupling, generator to receiver input, from the +15 and +5 dBm steps: **HF+ −136.5 dB, Mini −135.3 dB** (predicted
−134.5). The pulse power measured directly at every weak step agrees with generator + coupling within 1.2 dB, so the
path is linear and leakage does not set the level.

| Test | Radio | Generator dBm | Pulse at receiver dBm | Noise dBm/Hz | Pulse / N0 dB-Hz | Detected (of ~50) | False | TagTracker note |
|---|---|---|---|---|---|---|---|---|
| 0 | HF+ | off | – | −163.9 | – | 0 | 0 | – |
| 1 | HF+ | +15 | −121.5 | −163.3 | 41.7 | 50 | 0 | most all |
| 2 | HF+ | +5 | −131.5 | −163.3 | 31.7 | 53 | 0 | most all |
| 4 | HF+ | 0 | −136.5 | −163.1 | 26.5 | 12 | 0 | a couple |
| 5 | HF+ | −1 | −137.5 | −164.0 | 26.5 | 3 | 0 | none |
| 6 | HF+ | −2 | −138.5 | −164.0 | 25.5 | 3 | 0 | none |
| 7 | HF+ | −3 | −139.5 | −163.7 | 24.1 | 0 | 0 | none |
| 8 | HF+ | −4 | −140.5 | −164.1 | 23.6 | 0 | 0 | none |
| 3 | HF+ | −5 | −141.5 | −163.6 | 22.1 | 0 | 0 | none |
| 9 | Mini | off | – | −161.6 | – | 0 | 0 | – |
| 10 | Mini | +15 | −120.3 | −162.0 | 41.7 | 51 | 0 | most all |
| 11 | Mini | +5 | −130.3 | −161.4 | 31.0 | 31 | 2 | most all |
| 13 | Mini | 0 | −135.3 | −162.5 | 27.2 | 3 | 0 | none |
| 14 | Mini | −1 | −136.3 | −162.4 | 26.1 | 0 | 0 | none |
| 15 | Mini | −2 | −137.3 | −162.3 | 25.0 | 0 | 2 | a couple |
| 16 | Mini | −3 | −138.3 | −162.5 | 24.2 | 0 | 0 | none |
| 17 | Mini | −4 | −139.3 | −161.4 | 22.0 | 0 | 2 | none |
| 12 | Mini | −5 | −140.3 | −162.1 | 21.8 | 0 | 3 | a couple |

Pulse at receiver = generator + coupling. Detected = confirmed pulses at the generator's frequency (the detector
confirms in groups of 3, one group per ~3 s segment).

**Threshold.** Both receivers behave the same once the noise is taken out:

- Detections start at about **26–27 dB-Hz** pulse power over noise density (a few groups per session).
- Every pulse is detected at **31 dB-Hz** and above (HF+); the Mini needs a little longer to lock on at that level (below).
- None below about 25 dB-Hz.
- The 50 % point lies between 27 and 31 dB-Hz. The run skipped from +5 to 0, so it is not resolved more finely.

On this bench (noise at −163 to −164 dBm/Hz for the HF+, −161.4 to −162.5 for the Mini), that is:

- **HF+:** first detections at −136.5 dBm, all pulses at −131.5 dBm.
- **Mini:** first detections at about −135 dBm, all pulses at −130 dBm or a little above.

The HF+ is about 1 dB better here only because its noise was about 1 dB lower.

The SNR the detector reports equals pulse/N0 − 19.6 dB on both receivers, at both strong steps. On that scale,
detections start at a detector SNR of about 7 dB, and every pulse is detected at about 12 dB.

In flight, use the same numbers against the in-flight noise: threshold ≈ N0(flight) + 27 dB for the onset, and
+31 dB for every pulse.

## Things to note

1. **The Mini's "a couple" at −5 and −2 were false detections, not the generator.** All 9 false confirmed pulses came
   from the Mini. They were 0.5–1.5 kHz below the generator (160.170947, 160.171079, 160.171868, 160.171967 MHz),
   across 4 sessions. The averaged spectra show no steady line at those frequencies, so these look like noise
   false alarms rather than an interferer. The HF+ had no false detections in 9 sessions.
2. **The Mini detected 3 real pulses at 0 dBm (test 13), logged as "none".**
3. **Slow lock-on at Mini +5.** For the first ~15 s the detector followed other peaks (−329 Hz and −132 Hz from the
   centre) before locking on to the generator at +493 Hz. After that it caught 31 of about 36 pulses. The HF+ locked
   on within the first segment at every strong step.
4. **Test 9 was recorded on the Mini.** It is logged as "HF+ off", but the 01:14:06 UTC session ran airspy_rx, so it
   is the Mini's off baseline. The HF+ off baseline is test 0.
5. **Bench noise was above the receivers' own noise:** about 3 dB for the HF+ (own −166.8 dBm/Hz) and 5 dB for the
   Mini (own −167.6), with the motors off.
6. **The Mini's channel rate is 0.1 % low.** The 1 s generator period measures 3746.3 samples on the Mini (3750
   nominal) and 3839.9 on the HF+ (3840 nominal), so the Mini's channel rate is about 3746 S/s. That is a drift of
   about 1 ms per second against the detector's assumed timing. This is harmless at the detector's 60 ms
   uncertainty, but worth a look.

## For the field day

The detection transition spans about 5 dB. Step the generator in 1 dB increments through that range, after a coarse
pass that finds where detections drop out. If there is bench time, the gap between +5 and 0 dBm (+4, +3, +2, +1) would
pin down the 50 % point: about 6 min per receiver.
