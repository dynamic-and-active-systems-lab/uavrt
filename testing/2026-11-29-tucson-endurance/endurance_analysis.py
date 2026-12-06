#!/usr/bin/env python3
"""Endurance test, 2026-11-29 morning (Tucson): PX4 power/temperature and Pi under-voltage timeline.

Reads ../PX4_LOGS/log_208 (flight 1) and log_209 (flight 2, the endurance flight) with pyulog, and the
MavlinkTagController logs in ../HERELINK_LOGS (Pi heartbeat throttle flags and CPU temperature). The
Pi clock is wrong until it steps to GPS time ("CLOCK_SYNC stepped ... +N s"); lines before that step
are corrected by N. Writes flight2_per_second.csv, pi_events.csv, summary.json and fig_*.png here.
Usage: python3 endurance_analysis.py
"""
import os, re, csv, json, datetime as dt, numpy as np
from pyulog import ULog
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "..")
UTC = dt.timezone.utc

def load(name):
    u = ULog(os.path.join(R, "PX4_LOGS", name)); D = {}
    for d in u.data_list: D.setdefault(d.name, []).append(d.data)
    g = D["vehicle_gps_position"][0] if "vehicle_gps_position" in D else D["sensor_gps"][0]
    i = np.flatnonzero(g["time_utc_usec"] > 0)[0]; off = (g["time_utc_usec"][i] - g["timestamp"][i]) / 1e6
    st = D["vehicle_status"][0]; a = np.flatnonzero(st["arming_state"] == 2)
    return u, D, off, st["timestamp"][a[0]] / 1e6, st["timestamp"][a[-1]] / 1e6

def series(D, topic, field, inst=0):
    d = D[topic][inst]; return d["timestamp"] / 1e6, d[field].astype(float)

def per_second(D, t_arm, t_dis):
    grid = np.arange(np.floor(t_arm) - 60, np.ceil(t_dis) + 60)
    cols = {"battery_v": ("battery_status", "voltage_v", 0), "battery_a": ("battery_status", "current_a", 0),
            "discharged_mah": ("battery_status", "discharged_mah", 0), "cube_5v": ("system_power", "voltage5v_v", 0),
            "baro_c": ("sensor_baro", "temperature", 0), "imu0_c": ("sensor_accel", "temperature", 0),
            "imu1_c": ("sensor_accel", "temperature", 1), "imu2_c": ("sensor_accel", "temperature", 2)}
    out = {"t": grid}
    for k, (tp, f, i) in cols.items():
        t, v = series(D, tp, f, i); idx = np.searchsorted(t, grid)
        out[k] = np.array([v[(t >= g) & (t < g + 1)].mean() if ((t >= g) & (t < g + 1)).any() else np.nan for g in grid])
        if k == "cube_5v": out["cube_5v_min"] = np.array([v[(t >= g) & (t < g + 1)].min() if ((t >= g) & (t < g + 1)).any() else np.nan for g in grid])
    t, z = series(D, "vehicle_local_position", "z"); zi = np.interp(grid, t, z); z0 = np.interp(t_arm, t, z)
    out["height_m"] = -(zi - z0)
    return out

def pi_events(fn):
    ev, corr, last, start = [], 0.0, None, None
    lines = open(os.path.join(R, "HERELINK_LOGS", fn), errors="replace").read().splitlines()
    m = [re.search(r"CLOCK_SYNC stepped system clock \+([\d.]+) s to GPS time \((\d{4}-\d\d-\d\d) .* -> (\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d) UTC", l) for l in lines]
    step = next((x for x in m if x), None); seen = False
    for l in lines:
        mt = re.match(r"\[(\d\d):(\d\d):(\d\d)\|", l)
        if not mt: continue
        if "CLOCK_SYNC stepped" in l: seen = True
        day = step.group(3 if seen else 2); t = dt.datetime.strptime(f"{day} {':'.join(mt.groups())}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC).timestamp()
        if not seen and step: t += float(step.group(1))
        start = t if start is None else start; last = t
        c = re.search(r"throttle flags changed: (\w+) -> (\w+) firmware_bits:(0x[0-9a-f]+) cpu_temp_c:([\d.]+)", l)
        if c: ev.append(dict(utc=t, frm=c.group(1), to=c.group(2), bits=c.group(3), cpu_c=float(c.group(4))))
    return ev, start, last

# ---- Flight 2 (endurance)
u2, D2, off2, arm2, dis2 = load("log_209_2026-11-29-09-41-18.ulg")
P = per_second(D2, arm2, dis2); m = (P["t"] - arm2) / 60
ev, pi_start, pi_last = pi_events("MavlinkTagController.log.1")
evp, pip_start, _ = pi_events("MavlinkTagController.log")
ev1, pi1_start, pi1_last = pi_events("MavlinkTagController.log.2")
tm = lambda utc: (utc - off2 - arm2) / 60   # UTC -> minutes since arming, flight 2
spans, cur = [], None
for e in ev:
    if e["to"] == "UNDERVOLTAGE": cur = tm(e["utc"])
    elif cur is not None: spans.append((cur, tm(e["utc"]))); cur = None
if cur is not None: spans.append((cur, tm(pi_last)))
spans_air = [s for s in spans if s[1] > 0]
hv = np.flatnonzero((m > 2) & (P["height_m"] > 30)); DESC = float(m[hv[-1]])   # last second above 30 m: start of the descent
PI_GONE = (tm(pi_last), tm(pi_last) + 1.0)        # last log line is a 60 s heartbeat summary, so the Pi stopped within the next minute

def at(col, minute): return float(np.interp(minute, m, P[col]))
dis_i = np.argmin(abs(m - (dis2 - arm2) / 60))
hover = (m > 2) & (m < 19)
S = dict(
    flight2=dict(arm_utc=dt.datetime.fromtimestamp(off2 + arm2, UTC).isoformat(), disarm_utc=dt.datetime.fromtimestamp(off2 + dis2, UTC).isoformat(),
                 armed_min=round((dis2 - arm2) / 60, 2), battery_v_start=round(at("battery_v", 0.5), 2), battery_v_end_under_load=round(float(np.nanmin(P["battery_v"][(m > 0) & (m < (dis2 - arm2) / 60)])), 2),
                 discharged_mah=round(float(np.nanmax(P["discharged_mah"])), 0), capacity_mah=float(u2.initial_parameters.get("BAT1_CAPACITY", np.nan)),
                 hover_current_a_mean=round(float(np.nanmean(P["battery_a"][hover])), 1), max_height_m=round(float(np.nanmax(P["height_m"])), 1),
                 cube_5v_mean=round(float(np.nanmean(P["cube_5v"][(m > 0) & (m < 28)])), 3), cube_5v_min=round(float(np.nanmin(P["cube_5v_min"][(m > 0) & (m < 28)])), 3),
                 cube_temp_c_end={k: round(at(k, 27), 1) for k in ("baro_c", "imu0_c", "imu1_c", "imu2_c")},
                 cube_temp_c_start={k: round(at(k, 0.5), 1) for k in ("baro_c", "imu0_c", "imu1_c", "imu2_c")},
                 bat2_source=float(u2.initial_parameters.get("BAT2_SOURCE", np.nan))),
    pi_flight2=dict(boot_utc=dt.datetime.fromtimestamp(pi_start, UTC).isoformat(), last_log_utc=dt.datetime.fromtimestamp(pi_last, UTC).isoformat(),
                    last_log_min=round(tm(pi_last), 1), uv_events=len([e for e in ev if e["to"] == "UNDERVOLTAGE"]),
                    first_uv_air_min=round(min(s[0] for s in spans_air), 1), battery_v_at_first_uv=round(at("battery_v", min(s[0] for s in spans_air)), 2),
                    battery_v_at_last_log=round(at("battery_v", tm(pi_last)), 2), descent_start_min=round(DESC, 1), battery_v_at_descent=round(at("battery_v", DESC), 2),
                    cpu_c_min=min(e["cpu_c"] for e in ev), cpu_c_max=max(e["cpu_c"] for e in ev), bits=sorted({e["bits"] for e in ev}),
                    uv_fraction_after_first=round(sum(min(b, tm(pi_last)) - a for a, b in spans_air) / (tm(pi_last) - min(s[0] for s in spans_air)), 2)),
    pi_flight1=dict(boot_utc=dt.datetime.fromtimestamp(pi1_start, UTC).isoformat(), last_log_utc=dt.datetime.fromtimestamp(pi1_last, UTC).isoformat(), uv_events=len(ev1)),
    pi_after_landing=dict(uv_events=len([e for e in evp if e["to"] == "UNDERVOLTAGE"]), cpu_c=[e["cpu_c"] for e in evp],
                          first_event_utc=dt.datetime.fromtimestamp(evp[0]["utc"], UTC).isoformat() if evp else None))
u1, D1, off1, arm1, dis1 = load("log_208_2026-11-29-09-02-26.ulg")
P1 = per_second(D1, arm1, dis1); m1 = (P1["t"] - arm1) / 60; a1 = (m1 > 0) & (m1 < (dis1 - arm1) / 60)
S["flight1"] = dict(arm_utc=dt.datetime.fromtimestamp(off1 + arm1, UTC).isoformat(), armed_min=round((dis1 - arm1) / 60, 2),
                    battery_v_start=round(float(np.nanmax(P1["battery_v"][a1])), 2), battery_v_end=round(float(np.nanmin(P1["battery_v"][a1])), 2),
                    cube_5v_mean=round(float(np.nanmean(P1["cube_5v"][a1])), 3), max_height_m=round(float(np.nanmax(P1["height_m"][a1])), 1))
json.dump(S, open(os.path.join(H, "summary.json"), "w"), indent=1)
with open(os.path.join(H, "flight2_per_second.csv"), "w", newline="") as f:
    w = csv.writer(f); keys = ["height_m", "battery_v", "battery_a", "discharged_mah", "cube_5v", "cube_5v_min", "baro_c", "imu0_c", "imu1_c", "imu2_c"]
    w.writerow(["utc", "min_since_arm"] + keys)
    for i, t in enumerate(P["t"]): w.writerow([dt.datetime.fromtimestamp(off2 + t, UTC).strftime("%H:%M:%S"), round(m[i], 3)] + [("" if np.isnan(P[k][i]) else round(float(P[k][i]), 3)) for k in keys])
with open(os.path.join(H, "pi_events.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["log", "utc", "min_since_arm_flight2", "from", "to", "firmware_bits", "cpu_temp_c"])
    for name, E in (("flight 2 (log.1)", ev), ("after landing (log)", evp)):
        for e in E: w.writerow([name, dt.datetime.fromtimestamp(e["utc"], UTC).strftime("%H:%M:%S"), round(tm(e["utc"]), 2), e["frm"], e["to"], e["bits"], e["cpu_c"]])

# ---- Figures
C = dict(v="#1f5fa8", a="#c25a1c", h="#3b7d3b", uv="#e0a020", red="#b02020", grey="#555555")
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .3})
def shade(ax, label=True):
    for i, (a, b) in enumerate(spans_air):
        ax.axvspan(max(a, -2), b, color=C["uv"], alpha=.35, lw=0, label="Pi under-voltage flag set" if (label and i == 0) else None)
    ax.axvspan(*PI_GONE, color=C["red"], alpha=.18, lw=0, label="Pi stops (last log line + 1 min)" if label else None)
xl = (-1, (dis2 - arm2) / 60 + 1)
fig, ax = plt.subplots(3, 1, figsize=(8, 7.2), sharex=True, dpi=150)
ax[0].plot(m, P["height_m"], color=C["h"]); ax[0].set_ylabel("Height above\ntakeoff (m)"); shade(ax[0])
ax[0].annotate("descent", (DESC, 30), xytext=(DESC + 1.2, 33), fontsize=8, color=C["grey"], arrowprops=dict(arrowstyle="->", color=C["grey"], lw=.8))
ax[1].plot(m, P["battery_v"], color=C["v"]); ax[1].set_ylabel("Battery (V)"); shade(ax[1], False)
ax[2].plot(m, P["battery_a"], color=C["a"], lw=.8); ax[2].set_ylabel("Battery current (A)"); shade(ax[2], False); ax[2].set_ylim(0, 25)
ax[2].set_xlabel("Minutes since arming (flight 2)"); ax[2].set_xlim(*xl); ax[0].legend(loc="center right", fontsize=8, frameon=False)
fig.suptitle("Flight 2: height, battery and the Pi's under-voltage flag", x=.06, ha="left", fontsize=11); fig.tight_layout(); fig.savefig(os.path.join(H, "fig_flight2_overview.png")); plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 3.2), dpi=150)
ax.plot(m, P["cube_5v"], color=C["v"], label="Cube 5 V input, 1 s mean"); ax.plot(m, P["cube_5v_min"], color=C["v"], alpha=.4, lw=.7, label="1 s minimum")
shade(ax); ax.set_ylim(4.5, 5.3); ax.axhline(4.63, color=C["red"], lw=.8, ls=":"); ax.text(xl[1] - .2, 4.645, "Pi 5 under-voltage threshold, about 4.63 V (for scale; the Pi is on OUT-2)", color=C["red"], fontsize=7.5, ha="right")
ax.set_xlim(*xl); ax.set_ylabel("Volts"); ax.set_xlabel("Minutes since arming (flight 2)"); ax.legend(fontsize=8, frameon=False, loc="center left", bbox_to_anchor=(0, .42), ncol=2)
ax.set_title("Cube supply (PM12S-4A OUT-1) held steady while the Pi on OUT-2 flagged under-voltage", loc="left", fontsize=10); fig.tight_layout(); fig.savefig(os.path.join(H, "fig_cube_5v.png")); plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
for k, lab, cl in (("baro_c", "Cube barometer", "#1f5fa8"), ("imu0_c", "Cube IMU 1", "#3b7d3b"), ("imu1_c", "Cube IMU 2", "#7a5195"), ("imu2_c", "Cube IMU 3", "#999999")):
    ax.plot(m, P[k], color=cl, label=lab, lw=1)
ax.scatter([tm(e["utc"]) for e in ev], [e["cpu_c"] for e in ev], s=12, color=C["a"], zorder=3, label="Pi CPU (reported at each flag change)")
ax.axhline(80, color=C["red"], ls="--", lw=1); ax.text(xl[0] + .2, 81, "Pi 5 starts throttling for heat at about 80 °C", color=C["red"], fontsize=8)
shade(ax, False); ax.set_ylim(20, 88); ax.set_xlim(*xl); ax.set_ylabel("°C"); ax.set_xlabel("Minutes since arming (flight 2)")
ax.legend(fontsize=7.5, frameon=False, ncol=3, loc="lower center"); ax.set_title("Temperatures stayed far below any limit", loc="left", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(H, "fig_temperatures.png")); plt.close(fig)
print(json.dumps(S, indent=1))
