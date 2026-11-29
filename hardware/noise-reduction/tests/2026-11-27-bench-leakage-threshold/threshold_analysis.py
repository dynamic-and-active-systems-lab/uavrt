#!/usr/bin/env python3
"""Bench detection-threshold test, 2026-11-27 evening (local), drone on the bench, motors off.

Tabor LS3081P, pattern 15 ms on / 985 ms off at 160.1725 MHz -> pads 20+30A+30B (79.53 dB) -> 88 cm
coax -> stub antenna -> 10 m -> drone whip (in PVC) -> 15 ft coax + choke -> receiver. Tag entry 160.172 MHz.

For each Pi session (DRONE_LOGS/Logs/Logs-Detectors-*) this matches the TimeLogs.xlsx step and the
Herelink pulse CSV (by the pulse UTC times), then from the detector's IQ recording (data_record, unity
gain chain, so the bench calibration applies: dBm = reading - k):
  N0     noise density, dBm/Hz (256-pt Hann, median over time and inner 80 % of band, +1.59 dB to mean)
  pulse  received pulse power, dBm: band-limited (+-100 Hz around the tone) power folded at the 1 s
         pulse period, 15 ms window at the peak, noise removed, corrected for the pulse energy outside
         +-100 Hz. Reliable to about -141 dBm (the generator-off sessions give a bias of -147/-141).
  model  generator setting + coupling, the coupling taken from the +15 and +5 dBm steps (high SNR).
Detections are the confirmed pulses in the Herelink CSV within 100 Hz of the generator's frequency;
others are counted as false.
Usage: python3 threshold_analysis.py   (writes threshold_results.csv and threshold_detection.png)
"""
import glob, os, csv, datetime as dt, numpy as np, openpyxl
H = os.path.dirname(os.path.abspath(__file__)); L = os.path.join(H, "DRONE_LOGS", "Logs"); P = os.path.join(H, "HERELINK_LOGS", "Logs")
CFG = {"HF+": dict(k=24.112, fs=3840.0, f0=480.0, per=3839.9), "Mini": dict(k=59.857, fs=3750.0, f0=490.0, per=3746.3)}
GEN_HZ = 160172480; TOL = 100

def iq(path, c):
    fs, k = c["fs"], c["k"]
    x = np.fromfile(path, dtype=np.complex64).astype(np.complex128)[int(2 * fs):]; n = len(x)
    nf = 256; w = np.hanning(nf); m = n // nf
    S = np.fft.fftshift(np.abs(np.fft.fft(x[:m * nf].reshape(m, nf) * w, axis=1)) ** 2 / ((w ** 2).sum() * fs), axes=1)
    n0 = 10 * np.log10(np.median(S[:, int(.1 * nf):int(.9 * nf)])) + 1.59 - k
    f = np.fft.fftfreq(n, 1 / fs); e = np.abs(np.fft.ifft(np.where(np.abs(f - c["f0"]) <= 100, np.fft.fft(x), 0))) ** 2
    nb = 10 ** ((n0 + k) / 10) * 200; per = c["per"]; win = int(.015 * fs)
    idx = (np.arange(int((n - 1) // per))[:, None] * per + np.arange(int(per))[None, :]).astype(int)
    sm = np.convolve(e[idx].mean(0), np.ones(win) / win, "same"); ph = int(np.argmax(sm))
    t = np.zeros(4096); t[:win] = 1; T = np.abs(np.fft.fft(t)) ** 2; frac = T[np.abs(np.fft.fftfreq(4096, 1 / fs)) <= 100].sum() / T.sum()
    pm = max(sm[ph] - nb, 1e-30) / frac
    return n0, 10 * np.log10(pm) - k, n / fs + 2

# TimeLogs: start times are local (MST = UTC-7)
wb = openpyxl.load_workbook(os.path.join(H, "TimeLogs.xlsx"), data_only=True); rows = list(wb.active.iter_rows(values_only=True))[1:]
steps = [dict(test=r[0], logged_radio=r[1], start=dt.datetime(2026, 11, 28, (r[2].hour + 7) % 24, r[2].minute, r[2].second), gen=r[3], seen=r[4]) for r in rows]
pcsv = []
for f in sorted(glob.glob(os.path.join(P, "Pulse-*.csv"))):
    R = [l.split(",") for l in open(f) if l.strip() and not l.startswith("#") and l.split(",")[0].strip() == "7"]
    pcsv.append((f, [(float(r[3]), int(r[2]), float(r[5]), float(r[9])) for r in R]))
out = []
for d in sorted(os.listdir(L)):
    s0 = dt.datetime.strptime(d[-19:], "%Y-%m-%d_%H-%M-%S"); radio = "HF+" if os.path.exists(os.path.join(L, d, "airspyhf_zeromq_rx.log")) else "Mini"
    st = min(steps, key=lambda s: abs((s["start"] - s0).total_seconds()))
    n0, pw, secs = iq(glob.glob(os.path.join(L, d, "data_record.*.bin"))[0], CFG[radio])
    t0 = s0.replace(tzinfo=dt.timezone.utc).timestamp()
    pul = [p for f, ps in pcsv for p in ps if t0 <= p[0] < t0 + 85]
    true = [p for p in pul if abs(p[1] - GEN_HZ) <= TOL]; false = [p for p in pul if abs(p[1] - GEN_HZ) > TOL]
    out.append(dict(session=d[-19:], test=st["test"], radio=radio, generator_dBm=st["gen"], seen_on_tagtracker=st["seen"],
                    noise_dBm_per_Hz=round(n0, 2), pulse_measured_dBm=round(pw, 2), detections=len(true), false_detections=len(false),
                    false_freqs_hz=" ".join(sorted({str(p[1]) for p in false})), det_snr_median=round(float(np.median([p[2] for p in true])), 1) if true else "",
                    record_s=round(secs, 1)))
for radio in CFG:
    ref = [r["pulse_measured_dBm"] - r["generator_dBm"] for r in out if r["radio"] == radio and r["generator_dBm"] in (15, 5)]
    cpl = float(np.mean(ref))
    for r in out:
        if r["radio"] != radio: continue
        r["coupling_db"] = round(cpl, 2)
        if r["generator_dBm"] == "OFF": r["pulse_model_dBm"] = r["pulse_over_N0_dBHz"] = ""; continue
        r["pulse_model_dBm"] = round(r["generator_dBm"] + cpl, 2); r["pulse_over_N0_dBHz"] = round(r["pulse_model_dBm"] - r["noise_dBm_per_Hz"], 2)
cols = ["session", "test", "radio", "generator_dBm", "pulse_model_dBm", "pulse_measured_dBm", "noise_dBm_per_Hz", "pulse_over_N0_dBHz",
        "detections", "false_detections", "false_freqs_hz", "det_snr_median", "seen_on_tagtracker", "coupling_db", "record_s"]
with open(os.path.join(H, "threshold_results.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(out)
for r in out: print({k: r[k] for k in cols})

import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(7, 4), dpi=150)
for radio, mk, col in (("HF+", "o", "#2a6fb0"), ("Mini", "s", "#c0602a")):
    rr = sorted([r for r in out if r["radio"] == radio and r["generator_dBm"] != "OFF"], key=lambda r: r["pulse_over_N0_dBHz"])
    ax.plot([r["pulse_over_N0_dBHz"] for r in rr], [min(r["detections"], 50) / 50 * 100 for r in rr], marker=mk, color=col, label=radio)
    for r in rr: ax.annotate(f'{r["generator_dBm"]:+d}', (r["pulse_over_N0_dBHz"], min(r["detections"], 50) / 50 * 100), textcoords="offset points", xytext=(4, 4), fontsize=7, color=col)
ax.set_xlabel("pulse power over noise density, dB-Hz (labels: generator dBm)"); ax.set_ylabel("pulses detected, % of ~50")
ax.set_title("Bench detection threshold, drone motors off, 10 m radiated"); ax.grid(alpha=.3); ax.legend(); fig.tight_layout()
fig.savefig(os.path.join(H, "threshold_detection.png"))
