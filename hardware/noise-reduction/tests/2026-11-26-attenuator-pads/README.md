# Attenuator pads for the signal-generator field tests, 2026-11-26

Mini-Circuits VAT-W2 fixed attenuators (50 Ω, 2 W, DC–6 GHz, SMA male–female), bought for the Tabor
LS3081P marginal-signal tests: one 10 dB, one 20 dB, two 30 dB (labelled A and B). Measured by Michael
on the NanoVNA-H4 (Zeenko ZN401, firmware 1.2.43) with the 2026-11-17 calibration (100–220 MHz). Each
pad was measured with the 30 cm calibration thru cable from port 1 and the pad screwed straight onto
port 2, so the thru cable is part of the reference and no thru correction applies (unlike some
2026-11-17 readings). Files exported by NanoVNA-Saver at 101 points; `measurement_notes.csv` holds
Michael's setup notes.

## Checks

- **Calibration still good:** the thru reads −0.018 dB over 150–170 MHz (`thru_check`).
- **Floor:** 50 Ω loads on both ports read −93 dB median, −87 dB worst, over 150–170 MHz
  (`load_50ohm_both_ports`). That is 27 dB or more below the 60 dB stacks and 57 dB below a single
  30 dB pad.

## Results, insertion loss averaged over 150–170 MHz

| Pad | Loss | At 160.17 MHz | Return loss |
|---|---|---|---|
| 10 dB (A) | **9.87 dB** | 9.88 | 44 dB |
| 20 dB (A) | **19.81 dB** | 19.81 | 55 dB |
| 30 dB (A) | **29.86 dB** | 29.85 | 46 dB |
| 30 dB (B) | **29.86 dB** | 29.85 | 47 dB |

Every pad is flat to within about 0.05 dB from 140 to 180 MHz and reads 0.1–0.2 dB under its nominal
value. Return losses of 44–55 dB mean the pads do not interact when chained.

## Stacks

| Stack | Sum of the pads | Measured | Measured − sum |
|---|---|---|---|
| 10 + 20 + 30A | 59.53 | 59.91 ± 0.04 | +0.38 |
| 10 + 20 + 30B | 59.53 | 59.88 ± 0.03 | +0.35 |

**The two 30 dB pads are interchangeable** (within 0.01 dB). **The stacks read about 0.35 dB more than
the sum, the same for both.** Mismatch between pads accounts for at most 0.01 dB and two extra SMA joints
for a few hundredths, so the rest is most likely the VNA itself at 60 dB down (its linearity, or leakage
coming within 27 dB of the signal). The Tabor-into-receiver check will settle it. For planning use the
sums below, with ±0.5 dB for stacks of three or four pads.

## Combinations for the field

| Attenuation | Pads | Sum of measured pads |
|---|---|---|
| 10 | 10 | 9.87 |
| 20 | 20 | 19.81 |
| 30 | 30 | 29.86 |
| 40 | 10 + 30 | 39.73 |
| 50 | 20 + 30 | 49.67 |
| 60 | 10 + 20 + 30 | 59.53 (measured 59.9) |
| 60 | 30 + 30 | 59.72 |
| 70 | 10 + 30 + 30 | 69.59 |
| 80 | 20 + 30 + 30 | 79.53 |
| 90 | 10 + 20 + 30 + 30 | 89.40 |
