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

## Interval scheme from Stephen (email to Michael, 2026-12-01)

The transmitters have four modes: a double pulse (unlikely to be heard) and the three below. Each
interval between pulses is one of a fixed set of values, in milliseconds:

| Mode | Range | Steps of 10 ms, except | Values (11 each) | Middle |
|---|---|---|---|---|
| Not nesting | 2000–2140 | without 2010, 2040, 2100, 2130 (with 2070) | 2000, 2020, 2030, 2050, 2060, 2070, 2080, 2090, 2110, 2120, 2140 | 2070 |
| Nesting | 1250–1390 | without 1260, 1320, 1350, 1380 (with 1290) | 1250, 1270, 1280, 1290, 1300, 1310, 1330, 1340, 1360, 1370, 1390 | 1320 |
| Mortality | 750–890 | without 790, 820, 850, 870 (with 760) | 750, 760, 770, 780, 800, 810, 830, 840, 860, 880, 890 | 820 |

- **Modes in March.** Stephen expects every bird to be in not-nesting mode in March, and none in
  mortality. A transmitter that has just been switched on starts in nesting mode for its first few
  days.
- **Data burst every 10 minutes.** The transmitter sends: a short pause, then 8 × (m_i beeps, pause,
  n_i beeps, 5 slow beeps). The 16 numbers (m_i, n_i) describe the bird's activity.
  - The fast beeps come at the next mode's speed: nesting speed for a not-nesting transmitter, and
    mortality speed for a nesting one.
  - With 2–11 beeps per number (the documented count is the digit plus 2), a burst can take a few
    minutes of every ten.
- **This replaces the "delays of up to ~120 ms" below.** The spread is 140 ms, in 10 ms steps, drawn
  from the sets above. Any two consecutive intervals can differ by up to 140 ms.

**Checked against the Ponui 2025 recordings:**
- **The test tag fits nesting mode.** Its intervals in the Day 3 raw recording were 1270, 1290, 1310
  and 1360 ms, all in the nesting set, consistent with a newly switched-on transmitter. The tags
  heard at 1.29 s in the 2025 pulse logs (2, 12, 24) were in nesting mode too.
- **The 2 s tags match not-nesting mode.** Their median intervals of 2.03–2.06 s fit the not-nesting
  set's mean of 2.070 s, within the detector's 10 ms time steps.
- **The second tag in the Day 3 recording was probably mid-burst, not in mortality mode.** Its
  intervals were 780, 790 and 830 ms, but 790 is not in the mortality set. That fits a nesting-mode
  transmitter sending its data burst at mortality speed, and so does the 3.8 s gap.

## Machine-readable channel (unconfirmed; superseded by Stephen's scheme above)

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
with `tools/analysis/pulse_intervals.py`, which prints the interval statistics for each tag. A pulse log is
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
   which fits the documented 1250 ms rate plus a delay of up to about 100 ms. These three tags are
   most likely test tags rather than birds: Michael (2026-11-29) says the birds are unlikely to be
   incubating in March, and the test tag in the Day 3 recordings (below) runs at this rate. The 2 s
   tags (birds in the normal state) spread from about 1.90 to 2.14 s.
2. **The interval changes from one pulse to the next.** Within a group of three, the second interval
   differs from the first by a median of 10–41 ms. That is the per-pulse delay the colleague
   described, and in the detector's terms it is jitter (`tipj`), not uncertainty in the mean
   (`tipu`).
3. **The detector cut off at 61 ms.** On every tag the largest difference within a group is exactly
   61 ms. Nothing exceeds it, so groups whose two intervals differed by more were most likely
   rejected and never logged. The logs cannot say how many. If the delays spread evenly over
   0–120 ms, about a quarter of groups would fall outside a 60 ms limit. (The steps of about 10 ms
   in these numbers are the detector's time resolution.)

### Two tags in the raw Airspy recordings, Ponui Day 3 (added 2026-11-29)

The two recordings from the afternoon of 18 March 2025
(`2025-03-18-Ponui-Day3-Tues/02-Afternoon_flights/DRONE LOGS/Logs-RawCapture-2025-03-18_04-13-46/`)
are raw Airspy Mini output, not processed by the Pi. Each is 8 s at 3 MS/s, taken in flights to
60 ft on the 15 ft coax: `airspy.1.dat` with the snap-on ferrites on the USB cable and `airspy.2.dat`
without. A test tag was out in a paddock about 100 m from the house. Two pulsed tags show up, about
240 kHz apart (the recordings do not store the tuned frequency):

| | Tag A (+581 kHz from the tuned frequency) | Tag B (+341 kHz) |
|---|---|---|
| Pulse width, half power | **16.5–17.0 ms** (13 pulses, both recordings) | **16.6–16.8 ms** (5 pulses) |
| Intervals | 1270, 1270, 1290, 1310, 1360 ms; 1310, 1360, 1270, 1270, 1290, 1310 ms | 830, 780, 790 ms, and one gap of 3840 ms |
| Reading | the 1250 ms rate plus 20–110 ms delays; most likely the test tag | the 750 ms (mortality) rate plus 30–80 ms delays; the gap is likely a pause in the data burst |
| Peak over noise in a 1 kHz band | about 30 dB with ferrites, about 22 dB without | about 23 dB (with ferrites) |

The pulse width is measured after a 1 kHz filter, which widens a pulse by well under 1 ms, so the
tags send pulses of about 17 ms. Read with `tools/analysis/tag_pulse_width.py`.

### Recommended TagTracker settings for March (revised 2026-12-01)

Not for the November 2026 flight tests, which keep the 2025 settings. Running list of trip changes:
`fieldwork/trips/2027-03-ponui.md`.

| Setting | 2025 | Recommended | Why |
|---|---|---|---|
| Pulse width (`tp`) | 20 ms | 17 ms | Measured 16.5–17.0 ms on two tags (Day 3 raw recordings). |
| Rate 1 (`tip`) | 2.000 s | 2.070 s | Middle of the not-nesting set: the birds' normal mode in March. |
| Rate 2 (`tip2`) | 1.333 s | 1.320 s | Middle of the nesting set. It catches newly switched-on transmitters, and every not-nesting transmitter's 10-minute data burst. This replaces the mortality rate suggested on 2026-11-29. |
| Interval uncertainty (`tipu`) | 60 ms | 70 ms (75 with margin) | Each interval is the middle value ±70 ms. |
| Jitter (`tipj`) | 20 ms | 70 ms (75 with margin) | Consecutive intervals can differ by up to 140 ms. |

**What these settings rest on, and what is still unchecked:**
- **The 2025 cap is explained if the detector works like this.** Suppose it fits each group of three
  pulses to one steady interval within `tip` ± `tipu`, and lets each pulse sit up to `tipj` off that
  grid. Then a group passes only when its two intervals differ by no more than about 2 × `tipj`.
  With 2025's `tipj` of 20 ms, that is 40 ms plus the detector's 10 ms time steps, which matches the
  61 ms cap seen in every 2025 log.
- **Under that model,** 2025 rejected any group whose intervals differed by more than about 60 ms:
  roughly a third of groups, if consecutive values are independent. 70 ms on both parameters covers
  all of Stephen's patterns.
- **The model is inferred, not read from the source.** Confirm it in uavrt_detection's pulse-position
  search before changing the settings.
- **Then bench-test it.** Program the Tabor's pattern with intervals drawn from the not-nesting set,
  with a stretch at nesting speed for a data burst, and 17 ms pulses. Compare detections and false
  alarms for the 2025 settings against the new ones at the 2026-11-27 threshold levels. Wider
  tolerances let more noise through, and so cost a little sensitivity.
- **Mortality mode is not covered.** It isn't expected in March. A third detector could cover it if
  the Pi has the processing headroom.

## Open questions (waiting on colleague / Wildtech)

1. Exact timing spec of the machine channel: step size, range, framing, checksum.
2. ~~Pulse width~~ (about 17 ms, measured from the Day 3 recordings) and carrier frequency band of these tags.
3. What the "next-higher rate" is for data beeps when the background is already 80 ppm (mortality).
4. Which firmware version(s) his tags run (sets 8 vs 12 data values and their meaning).
5. Can we get recorded IQ / audio captures of these tags to test against?

## Sources

- Wildtech user manual, Haast CT V4.4 & Rowi CT V5.2 Chick Timer: https://wildtech.co.nz/downloads/Haast%20CT%20V4.4%20&%20Rowi%20CT%20V5.2.pdf
- DOC Kiwi Best Practice Manual (Sky Ranger, data stream description): https://www.doc.govt.nz/globalassets/documents/science-and-technical/sap262entire.pdf
- Chick Timer evaluation in little spotted kiwi, NZ J. Zoology 41(2):139–146: https://www.tandfonline.com/doi/full/10.1080/03014223.2014.886600
- Colleague email (pers. comm., Nov 2026): human vs machine transmission description.
