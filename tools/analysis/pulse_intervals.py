#!/usr/bin/env python3
"""Interpulse intervals of confirmed pulses in TagTracker pulse logs (Pulse-*.csv, message type 7).

For each tag, takes the confirmed groups of three pulses (same group_seq_counter, group_ind 1-2-3),
drops duplicate rows (the same pulse logged in more than one file), and prints the spread of the two
intervals in each group and how much the second interval differs from the first. Only pulses the
detector confirmed are in the logs, so the spread is bounded by the detector's own timing tolerance:
groups whose timing fell outside it are missing, not counted.

Usage: pulse_intervals.py <folder or Pulse-*.csv> [...]
Written 2026-11-29 for the kiwi Chick Timer tag timing note (fieldwork/tags/).
"""
import sys, os, glob, collections, numpy as np

def files(args):
    for a in args:
        yield from (sorted(glob.glob(os.path.join(a, "**", "Pulse-*.csv"), recursive=True)) if os.path.isdir(a) else [a])

def main(args):
    seen, G = set(), collections.defaultdict(list)
    for f in files(args):
        for line in open(f):
            r = [x.strip() for x in line.split(",")]
            if r[0] != "7" or (r[1], r[3]) in seen: continue
            seen.add((r[1], r[3])); G[(r[1], f, r[7])].append(float(r[3]))
    per_tag, diffs = collections.defaultdict(list), collections.defaultdict(list)
    for (tag, _, _), t in G.items():
        if len(t) != 3: continue
        i = np.diff(sorted(t)); per_tag[tag] += list(i); diffs[tag].append(abs(i[1] - i[0]))
    print("tag  groups  interval ms: median  p5   p95   min   max | |2nd-1st| ms: median  p90  max")
    for tag in sorted(per_tag, key=lambda s: -len(per_tag[s])):
        a = np.array(per_tag[tag]) * 1e3; d = np.array(diffs[tag]) * 1e3
        print(f"{tag:>3} {len(d):7d}  {np.median(a):12.0f} {np.percentile(a, 5):5.0f} {np.percentile(a, 95):5.0f} {a.min():5.0f} {a.max():5.0f} |"
              f" {np.median(d):17.0f} {np.percentile(d, 90):4.0f} {d.max():4.0f}")

if __name__ == "__main__":
    main(sys.argv[1:])
