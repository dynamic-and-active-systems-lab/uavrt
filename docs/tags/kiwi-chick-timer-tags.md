# Kiwi VHF tags: Wildtech Chick Timer / Egg Timer transmitters

Context brief for tag-tracking work (UAV-RT / TagTracker). Status: tag type confirmed from photos; the machine-readable timing scheme is **not yet specified**. A colleague who uses these tags has been asked for details.

## What they are

- **Wildtech New Zealand "smart" transmitters** running **Chick Timer™** (or the related **Egg Timer™**) firmware. Wildtech writes the firmware; the hardware has often been built by Sirtrack (now Lotek).
- Standard tags for kiwi monitoring by NZ DOC and kiwi trusts. An onboard motion sensor tracks nightly activity, and the firmware infers the bird's state from it (normal, incubating, dead).
- Firmware is species-specific (versions for NI brown kiwi, rowi, Haast tokoeka, etc.), so details below can vary by version.
- Wildtech also makes **Sky Ranger**, a receiver/logger flown in a fixed-wing aircraft. It reads data from these tags on a grid flight. This is probably what the machine-readable channel is for.

## Background pulse rate = bird state

| Mode | Rate | Nominal interpulse interval |
|---|---|---|
| Not incubating (normal) | 30 ppm | 2000 ms |
| Incubating | 48 ppm | 1250 ms |
| Mortality | 80 ppm | 750 ms |

## Human-readable data burst (every 10 minutes)

The background rate is interrupted every 10 minutes by a data sequence, counted by ear in the field.

From the colleague's email, each data value is sent as:

1. a pause
2. a set of beeps at the **next-higher rate** (e.g. 48 ppm beeps if the background is 30 ppm)
3. a shorter pause
4. a second set of beeps (also at the next-higher rate)
5. **5 beeps at the background rate** (separator)

This repeats for **8 data values**.

Details from Wildtech/DOC documentation (they fill in the email):
- The two beep groups are the **tens digit and units digit** of a two-digit number.
- **2 is added to each digit** so a zero is still audible. Decode as `digit = count - 2`.
- Typical values: days since change of state (e.g. days incubating), days since hatch, activity for each of the last several days, mean activity, and an estimate of remaining battery life.
- DOC's manual says "up to eight sets of two-digit numbers," which matches the email. Some firmware (a dual-incubating rowi/Haast version) sends **12** values, with ~3 s gaps between digit groups.

## Machine-readable channel (unconfirmed)

- The colleague says **the pauses vary slightly** so machines can read the data faster and more often than the 10-minute human burst. He described the intervals as differing from the nominal rates by **delays of up to ~120 ms**.
- Unknown: step size, which pulses or pauses carry data, framing/sync, payload, error checking. The scheme is proprietary to Wildtech.
- Working hypothesis (an assumption, not a fact): pulse-position modulation. Each interval = nominal period + an offset quantized into a few levels within 0–120 ms, giving a few bits per pulse.

## Implications for detection / tracking software

- **Don't assume a fixed interpulse interval.** Any interval-matching or pulse-train-prediction logic needs a tolerance of at least about +120 ms on top of the nominal period for each rate, or it will drop pulses.
- **Expect rate changes.** A single tag switches among 750, 1250 and 2000 ms base intervals depending on state. During each 10-minute burst it also runs at the next-higher rate, with long pauses between groups.
- The 10-minute data bursts will look like rate jumps and gaps. Treat them as normal, not as a lost tag or a second transmitter.
- If we decode the timing offsets, the tag's state and data could be read during a short UAV pass.

## What the Ponui 2025 pulse logs show (added 2026-11-29)

Read from the TagTracker pulse logs of the March 2025 Ponui trip (Days 1, 2 and 8 folders, 13 tags)
with `tools/pulse_intervals.py`, which prints the interval statistics for each tag. A pulse log is
the ground station's list of pulses the detector confirmed. The detector confirms pulses in groups
of three, so each group gives two intervals.

Settings flown at Ponui (detector config files, Day 8): pulse width `tp` 20 ms; a rate-switching
tag set up with two intervals, `tip` 2.000 s and 1.333 s; interval uncertainty `tipu` 60 ms; jitter
`tipj` 20 ms; three pulses per group (`K` 3). In the detector, `tipu` is a steady error in the mean
interval that adds up pulse by pulse, and `tipj` is a random error on each pulse that does not add
up (see `docs/SOFTWARE_CONTEXT.md`, "Timing semantics").

| | Tags 2, 12, 24 (the three heard most) | The 2 s tags (3, 5, 11, 13, 15, 21, 25) |
|---|---|---|
| Groups | 792 | 62 |
| Interval, median | 1287–1297 ms | 1956–2057 ms |
| Interval, 5th–95th percentile | 1246–1338 ms | about 1915–2120 ms |
| Difference between the two intervals in a group, median / largest | 10–41 / **61 ms** | 20–41 / **61 ms** |

1. **The "1.333 s" tags run at about 1.29 s.** The intervals sit between about 1.25 s and 1.34 s,
   which fits the documented incubating rate (1250 ms) plus a delay of up to about 100 ms. The 2 s
   tags spread from about 1.90 to 2.14 s.
2. **The interval changes from one pulse to the next.** Within a group of three, the second interval
   differs from the first by a median of 10–41 ms. That is the per-pulse delay the colleague
   described, and in the detector's terms it is jitter (`tipj`), not uncertainty in the mean
   (`tipu`).
3. **The detector cut off at 61 ms.** On every tag the largest difference within a group is exactly
   61 ms. Nothing exceeds it, so groups whose two intervals differed by more were most likely
   rejected and never logged. The logs cannot say how many. If the delays spread evenly over
   0–120 ms, about a quarter of groups would fall outside a 60 ms limit. (The steps of about 10 ms
   in these numbers are the detector's time resolution.)

### Implications for the TagTracker settings

The 2025 settings worked, but they probably dropped some groups. A test should come before any
change, because widening the timing tolerance also raises the false-alarm rate, or the threshold
needed to hold it, and so costs a little sensitivity.

- **Centre the intervals on what the tags do:** about 1.29–1.30 s rather than 1.333 s, and about
  2.03 s for the 2 s rate.
- **Move the tolerance from `tipu` to `tipj`:** for example `tipj` 60 ms and `tipu` 20 ms, against
  60 and 20 now.
- **Bench-test it with the Tabor first.** Program its pattern with a random 0–120 ms delay added to
  each interval. Compare detections and false alarms for the 2025 settings against the new ones, at
  the threshold levels from the 2026-11-27 bench test.
- **Mortality rate (750 ms) is not covered.** A tag is set up with two rates, and Ponui used 2.0 s
  and 1.33 s. Decide before the trip which two to use, or whether to run a second detector for 0.75 s.
- **Measure the pulse width.** The 20 ms flown was not checked against the tags. The Ponui IQ
  recordings (Days 2 and 8) contain strong pulses from tags 2, 12 and 24. Those also give every
  interval, not just the confirmed ones, so they can settle the delay spread without waiting on
  Wildtech.

## Open questions (waiting on colleague / Wildtech)

1. Exact timing spec of the machine channel: step size, range, framing, checksum.
2. Pulse width (ms) and carrier frequency band of these tags.
3. What the "next-higher rate" is for data beeps when the background is already 80 ppm (mortality).
4. Which firmware version(s) his tags run (sets 8 vs 12 data values and their meaning).
5. Can we get recorded IQ / audio captures of these tags to test against?

## Sources

- Wildtech user manual, Haast CT V4.4 & Rowi CT V5.2 Chick Timer: https://wildtech.co.nz/downloads/Haast%20CT%20V4.4%20&%20Rowi%20CT%20V5.2.pdf
- DOC Kiwi Best Practice Manual (Sky Ranger, data stream description): https://www.doc.govt.nz/globalassets/documents/science-and-technical/sap262entire.pdf
- Chick Timer evaluation in little spotted kiwi, NZ J. Zoology 41(2):139–146: https://www.tandfonline.com/doi/full/10.1080/03014223.2014.886600
- Colleague email (pers. comm., Nov 2026): human vs machine transmission description.
