# Cabled level check, 2026-11-27

Tabor LS3081P (CW 160.1725 MHz) → Mini-Circuits pads → 88 cm RG-316 → F10 choke → Airspy HF+ on the Mac
(drone settings, `cap.sh`), 10 s per capture. The 88 cm cable plus choke is the 2026-11-18 bench path, 0.6 dB
(NanoVNA, 2026-11-17). Pad values from the NanoVNA, 2026-11-26. Tone power in dBm at the HF+ input from the
2026-11-18 calibration. The Tabor's lowest setting on this unit is −20 dBm.

| Capture | Tabor | Pads | Expected at the HF+ | Measured | Difference |
|---|---|---|---|---|---|
| L00_load | (50 Ω load on the HF+) | — | own noise −166.8 dBm/Hz | −166.6 dBm/Hz | +0.2 |
| L01_rfoff_pad90 | RF off | 90 | no tone | no tone | — |
| L02_m20_pad90 | −20 dBm | 89.40 | −110.0 | −110.38 | −0.38 |
| L03_m10_pad90 | −10 dBm | 89.40 | −100.0 | −100.37 | −0.37 |
| L04_0_pad90 | 0 dBm | 89.40 | −90.0 | −90.32 | −0.32 |
| L05_p10_pad90 | +10 dBm | 89.40 | −80.0 | −80.29 | −0.29 |
| L06_m20_pad80 | −20 dBm | 79.53 | −100.1 | −100.49 | −0.39 |
| L07_m20_pad70 | −20 dBm | 69.59 | −90.2 | −90.50 | −0.30 |
| L08_m20_pad60 | −20 dBm | 59.72 | −80.3 | −80.48 | −0.18 |

1. **Generator steps are exact.** With the pads fixed, each 10 dB step of the Tabor read 10.01, 10.05 and 10.03 dB.
2. **Pad steps match the NanoVNA values** within 0.15 dB (90→80: 9.89 against 9.87; 80→70: 9.99 against 9.94;
   70→60: 10.02 against 9.87). The stacks add up: the 0.35 dB excess the NanoVNA showed for three-pad stacks on
   2026-11-26 was the VNA at 60 dB down, not the pads.
3. **Absolute levels read 0.2–0.4 dB low everywhere**, the same at every pad setting, so it is a constant: the
   Tabor's level (specified ±0.4 dB) or a little more path loss than 0.6 dB. Well inside what the field needs.
4. **The HF+ is linear to at least −80 dBm**, 10 dB beyond what 2026-11-18 showed.
5. **RF off is off:** no tone with the Tabor's RF off through 90 dB.
6. **The Mac's HF+ chain matches the drone's calibration:** own noise on a 50 Ω load −166.6 dBm/Hz against
   −166.8 on 2026-11-18.
