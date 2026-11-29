# Leakage check results, 2026-11-27

![Leakage test setup](leakage_test_setup.png)

**Distances and heights:** stub antenna and receive whip 10 m apart; the Tabor at the stub end of the 88 cm cable,
so also about 10 m from the whip; stub upright on a 27.9 cm (11 in) PVC stand; receive whip hung tip-down in a
1.93 m (6 ft 4 in) PVC pipe; Mac about 8 m behind the whip for captures 01–07 (closer for the 00 checkouts).
Diagram source: `leakage_test_setup.svg`.

Setup: `leakage_test_setup.png`. Airspy HF+ on the Mac (drone settings, via `cap.sh`), drone's 160.45 MHz
PHW150C whip hung tip-down in a 1.93 m (6 ft 4 in) PVC pipe, 15 ft RG-316 and the F10 choke. Tabor
LS3081P CW at 160.1725 MHz; stub antenna upright on a 27.9 cm (11 in) PVC stand, 10 m from the whip, fed
through the 88 cm RG-316. Mac on battery, about 8 m behind the whip. Analysed with a 20 s FFT (0.05 Hz
bins), tone power in dBm at the HF+ input from the 2026-11-18 bench calibration (the Mac and drone HF+
chains read the same within 0.0 dB on a 50 Ω load, checked today with `00_test_hf`).

| Capture | Tabor | Path | Tone at the HF+ |
|---|---|---|---|
| 00_checkout_ant_stack60_m10 | −10 dBm | 30A+30B → cable → stub | −124.7 dBm |
| 01_rf_off | RF off | termination on the Tabor | −156.6 (barely above noise) |
| 02_term_gen_p10 | +10 dBm | termination directly on the Tabor | −145.6 |
| 03_term_stack90_p10 | +10 dBm | 90 dB pads → cable → BNC-adapted termination | −126.6 |
| 04_ant_stack90_p10 | +10 dBm | 90 dB pads → cable → stub | −128.9 |
| 05_ant_stack60_p10 | +10 dBm | 30A+30B → cable → stub | −105.7 |
| 06_term_stack90-2_p10 | +10 dBm | as 03, SMA load from the VNA kit, joints tightened | −136.7 |
| 07_term_stack90-2-no_coax_p10 | +10 dBm | as 06 without the 88 cm cable | −140.9 |

Findings:

1. **The first termination leaked.** Its BNC adapter (or a loose joint) put out 10 dB more than the SMA load with
   tightened joints (03 against 06). Use SMA loads and wrench-tight SMA joints; keep BNC only at the stub.
2. **What leaks now is spread out:** the Tabor alone −145.6, the pad stack +5 dB, the 88 cm cable +4 dB more. A
   ferrite on the cable could gain at most about 4 dB, so it was not tried.
3. **With the 90 dB stack the leak was as strong as the stub's own signal** (03 ≈ 04; the stub alone would be about
   −135 dBm, from 05 less 29.7 dB). That is why 05 − 04 read 23 dB instead of 29.7.
4. **With the 30+30 stack the stub's signal is 31 dB above the remaining leak** (05 against 06): the leak changes
   readings by less than 0.03 dB. With an 80 dB stack it would be about 11 dB below. Do not use the full 90 dB
   stack where an absolute level matters.
5. **The stub radiates poorly at 160 MHz.** −10 dBm through 30A+30B reached the HF+ at −124.7 dBm over 10 m,
   about 15 dB below a free-space estimate for unity-gain antennas; expected for a stub resonant near 171 MHz
   and both antennas low.
6. **A weak steady signal near 160.1708 MHz** (−145 dBm, 650 Hz from the test tone, present with RF off) sits in
   the tag channel. Origin unknown; check whether the drone sees it.

For the field: keep the pads fixed during each hover and step only the generator level. The leak comes from the
same output, so it scales with the generator level along with the wanted signal and every step stays exact.
