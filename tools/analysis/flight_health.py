#!/usr/bin/env python3
"""Flight health: per-flight diagnostics from PX4 logs, kept as a running history, with a report that
flags anything out of limits or drifting against earlier flights.

Sources, in order of preference for the same flight:
  .ulg  the Cube's own PX4 log (full rate; everything below)
  .tlog the ground station's MAVLink telemetry (about 1-4 Hz; throttle, motor PWM, battery, Cube 5 V when
        sent, vibration, GPS, warnings). Its clock is the ground station's.
  MavlinkTagController.log*  the Pi's controller log: under-voltage events and CPU temperature, matched
        to flights by UTC (the Pi steps its clock to GPS time; earlier lines are corrected).

Usage (from the hub root):
  python3 tools/analysis/flight_health.py ingest <log files or folders> [--pi <Pi logs or folders>] [--note TEXT]
  python3 tools/analysis/flight_health.py report --since YYYY-MM-DD [--until YYYY-MM-DD] [--out report.md]
ingest adds or replaces one row per armed segment in testing/flight-health/history.csv; report compares
the flights in the date range with every earlier flight in the history (the baseline) and writes markdown.
Procedure and the meaning of every column: testing/flight-health/README.md. Changes made to the aircraft
go in testing/flight-health/events.csv (date, event, expected effect); the report lists those since the
last baseline flight so their effect can be checked.
Written 2026-11-30.
"""
import argparse, csv, datetime as dt, glob, hashlib, json, os, re, sys
import numpy as np, warnings
warnings.filterwarnings("ignore", category=RuntimeWarning)

HUB = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FH = os.path.join(HUB, "testing", "flight-health")
HIST = os.path.join(FH, "history.csv"); CONFIGS = os.path.join(FH, "configs.json"); EVENTS = os.path.join(FH, "events.csv")
UTC = dt.timezone.utc

# ---------------------------------------------------------------- limits (first guesses, 2026-11-30)
LIM = dict(
    split_warn=0.08, split_alert=0.15,          # motor balance: yaw (spin pairs), pitch, roll
    motor_hover_warn=0.75, motor_hover_alert=0.85,  # 99th percentile of the busiest motor in hover
    hover_thrust_abs_warn=0.60, hover_thrust_rise_warn=0.05,  # hover thrust at 23 V, absolute / above baseline
    vib_rise_warn=1.5, clip_warn=1,             # vibration: x baseline; any accelerometer clipping
    cube5v_warn=4.90, imu_temp_warn=65.0,
    gps_sats_warn=10, gps_eph_warn=2.0,
    mah_rise_warn=0.10,                         # charge per minute of hover, fraction above baseline
    pi_cpu_warn=70.0,
)
COLS = ["source", "file", "segment", "start_utc", "armed_min", "max_height_m", "hover_s", "batt_v_hover", "batt_a_hover",
        "hover_thrust", "hover_thrust_first2", "hover_thrust_last2", "hover_thrust_23v", "motor1", "motor2", "motor3", "motor4",
        "yaw_split", "pitch_split", "roll_split", "motor_p99_hover", "motor_max_armed", "accel_vib_med", "accel_vib_p95",
        "gyro_vib_p95", "accel_clip", "gyro_clip", "cube_5v_min", "cube_5v_med", "imu_temp_max", "baro_temp_max", "gps_sats_med",
        "gps_eph_p95", "mah_per_min_hover", "batt_v_min", "discharged_mah", "failsafe_s", "rc_lost_s", "gcs_lost_s",
        "warnings", "warning_text", "pi_uv_events", "pi_cpu_max", "pi_note", "config", "note"]
CFG_KEYS = ["SYS_AUTOSTART", "THR_MDL_FAC", "BAT1_SOURCE", "BAT1_A_PER_V", "BAT1_V_DIV", "BAT1_CAPACITY", "DSHOT_CONFIG",
            "PWM_MAIN_MIN1", "PWM_MAIN_MAX1"] + [f"PWM_MAIN_FUNC{i}" for i in range(1, 5)] + \
           [f"CA_ROTOR{i}_{k}" for i in range(4) for k in ("KM", "PX", "PY")]

def r(x, n=3):
    try:
        x = float(x); return "" if not np.isfinite(x) else round(x, n)
    except (TypeError, ValueError):
        return ""
med = lambda a: float(np.median(a)) if len(a) else np.nan
pct = lambda a, q: float(np.percentile(a, q)) if len(a) else np.nan

def thrust_at_23v(u, v, f):
    """Hover thrust command converted to what it would be at 23.0 V, with PX4's thrust model
    T = (1-f)u + f u^2 and thrust at a fixed command scaling with battery voltage squared (approximate)."""
    if not (np.isfinite(u) and np.isfinite(v) and v > 5): return np.nan
    T = ((1 - f) * u + f * u * u) * (v / 23.0) ** 2
    return (-(1 - f) + np.sqrt((1 - f) ** 2 + 4 * f * T)) / (2 * f) if f > 0 else T

def config_id(p):
    c = {k: (round(float(p[k]), 4) if k in p else None) for k in CFG_KEYS}
    h = hashlib.sha1(json.dumps(c, sort_keys=True).encode()).hexdigest()[:6]
    allc = json.load(open(CONFIGS)) if os.path.exists(CONFIGS) else {}
    if h not in allc:
        os.makedirs(FH, exist_ok=True); allc[h] = c; json.dump(allc, open(CONFIGS, "w"), indent=1, sort_keys=True)
    return h

def splits(m, p):
    """Motor balance from the rotor geometry: yaw = mean of the positive-KM rotors minus the negative-KM
    rotors; pitch = front minus back (PX); roll = right minus left (PY). Motor i is CA rotor i-1."""
    m = np.asarray(m, float); out = []
    for key in ("KM", "PX", "PY"):
        s = np.array([p.get(f"CA_ROTOR{i}_{key}", np.nan) for i in range(len(m))])
        if np.any(~np.isfinite(s)) or not (np.any(s > 0) and np.any(s < 0)): out.append(np.nan); continue
        out.append(m[s > 0].mean() - m[s < 0].mean())
    return out

# ---------------------------------------------------------------- .ulg
def from_ulg(path):
    from pyulog import ULog
    want = ["vehicle_status", "vehicle_local_position", "hover_thrust_estimate", "actuator_motors", "battery_status",
            "system_power", "vehicle_imu_status", "sensor_baro", "vehicle_gps_position", "sensor_gps", "failsafe_flags"]
    u = ULog(path, message_name_filter_list=want); P = u.initial_parameters; D = {}
    for d in u.data_list: D.setdefault(d.name, []).append(d.data)
    st = D["vehicle_status"][0]; armed = st["arming_state"] == 2
    edges = np.flatnonzero(np.diff(np.r_[0, armed.astype(int), 0]))
    segs = [(st["timestamp"][a], st["timestamp"][min(b, len(armed)) - 1]) for a, b in zip(edges[::2], edges[1::2])]
    segs = [s for s in segs if s[1] - s[0] > 30e6]
    g = D.get("vehicle_gps_position", D.get("sensor_gps", [None]))[0]; off = np.nan
    if g is not None:
        i = np.flatnonzero(g["time_utc_usec"] > 0)
        if len(i): off = (g["time_utc_usec"][i[0]] - g["timestamp"][i[0]]) / 1e6
    msgs = [(m.timestamp, m.log_level, m.message.strip()) for m in u.logged_messages]
    f = float(P.get("THR_MDL_FAC", 0.0)); cfg = config_id(P); rows = []
    lp = D["vehicle_local_position"][0]
    for k, (t0, t1) in enumerate(segs):
        z0 = np.interp(t0, lp["timestamp"], lp["z"])
        def hover(t, edge=20e6):
            vz = np.interp(t, lp["timestamp"], lp["vz"]); hz = z0 - np.interp(t, lp["timestamp"], lp["z"])
            return (t > t0 + edge) & (t < t1 - edge) & (np.abs(vz) < 0.2) & (hz > 3)
        arm = lambda t: (t >= t0) & (t <= t1)
        row = dict(source="ulg", file=os.path.basename(path), segment=k + 1, config=cfg,
                   start_utc=dt.datetime.fromtimestamp(off + t0 / 1e6, UTC).strftime("%Y-%m-%d %H:%M:%S") if np.isfinite(off) else "",
                   armed_min=r((t1 - t0) / 60e6, 2))
        m = arm(lp["timestamp"]); row["max_height_m"] = r(np.max(z0 - lp["z"][m]), 1)
        hs = hover(lp["timestamp"]); row["hover_s"] = r(hs.sum() / max(1, len(lp["timestamp"])) * (lp["timestamp"][-1] - lp["timestamp"][0]) / 1e6, 0)
        b = D["battery_status"][0]; hb = hover(b["timestamp"])
        row["batt_v_hover"] = r(med(b["voltage_v"][hb]), 2); row["batt_a_hover"] = r(med(b["current_a"][hb]), 1)
        row["batt_v_min"] = r(np.min(b["voltage_v"][arm(b["timestamp"])]), 2); row["discharged_mah"] = r(np.max(b["discharged_mah"][arm(b["timestamp"])]), 0)
        if hb.sum() > 10:
            th = (b["timestamp"][hb] - b["timestamp"][hb][0]) / 60e6
            row["mah_per_min_hover"] = r(np.polyfit(th, b["discharged_mah"][hb], 1)[0], 1) if th[-1] > 0.5 else ""
        if "hover_thrust_estimate" in D:
            h = D["hover_thrust_estimate"][0]; hh = hover(h["timestamp"]); x = h["hover_thrust"][hh]; tt = h["timestamp"][hh]
            if len(x):
                row["hover_thrust"] = r(med(x)); row["hover_thrust_first2"] = r(med(x[tt < tt[0] + 120e6])); row["hover_thrust_last2"] = r(med(x[tt > tt[-1] - 120e6]))
                row["hover_thrust_23v"] = r(thrust_at_23v(med(x), med(b["voltage_v"][hb]), f))
        if "actuator_motors" in D:
            a = D["actuator_motors"][0]; n = sum(1 for kk in a if kk.startswith("control[") and np.nanmax(np.abs(a[kk])) > 0)
            M = np.vstack([a[f"control[{i}]"] for i in range(n)]); ha = hover(a["timestamp"])
            if ha.sum():
                mm = np.median(M[:, ha], axis=1)
                for i in range(min(4, n)): row[f"motor{i + 1}"] = r(mm[i])
                ys, ps, rs = splits(mm, P); row.update(yaw_split=r(ys), pitch_split=r(ps), roll_split=r(rs), motor_p99_hover=r(np.percentile(M[:, ha], 99, axis=1).max()))
            row["motor_max_armed"] = r(np.nanmax(M[:, arm(a["timestamp"])]))
        if "vehicle_imu_status" in D:
            v = D["vehicle_imu_status"][0]; hv = hover(v["timestamp"]); av = arm(v["timestamp"])
            row.update(accel_vib_med=r(med(v["accel_vibration_metric"][hv]), 2), accel_vib_p95=r(pct(v["accel_vibration_metric"][hv], 95), 2),
                       gyro_vib_p95=r(pct(v["gyro_vibration_metric"][hv], 95), 4))
            clip = lambda pre: int(sum(np.ptp(d[f"{pre}[{j}]"][arm(d["timestamp"])]) for d in D["vehicle_imu_status"] for j in range(3) if arm(d["timestamp"]).any()))
            row["accel_clip"] = clip("accel_clipping"); row["gyro_clip"] = clip("gyro_clipping")
            row["imu_temp_max"] = r(max(np.nanmax(d["temperature_accel"][arm(d["timestamp"])]) for d in D["vehicle_imu_status"] if arm(d["timestamp"]).any()), 1)
        if "system_power" in D:
            s = D["system_power"][0]; a5 = arm(s["timestamp"]); row["cube_5v_min"] = r(np.min(s["voltage5v_v"][a5])); row["cube_5v_med"] = r(med(s["voltage5v_v"][a5]))
        if "sensor_baro" in D:
            s = D["sensor_baro"][0]; row["baro_temp_max"] = r(np.max(s["temperature"][arm(s["timestamp"])]), 1)
        if g is not None:
            ag = arm(g["timestamp"]); row["gps_sats_med"] = r(med(g["satellites_used"][ag]), 0); row["gps_eph_p95"] = r(pct(g["eph"][ag], 95), 2)
        dtv = np.diff(st["timestamp"], append=st["timestamp"][-1]) / 1e6; ast = arm(st["timestamp"])
        if "failsafe" in st: row["failsafe_s"] = r(np.sum(dtv[ast & (st["failsafe"] > 0)]), 0)
        if "failsafe_flags" in D:
            ff = D["failsafe_flags"][0]; af = arm(ff["timestamp"]); dtf = np.diff(ff["timestamp"], append=ff["timestamp"][-1]) / 1e6
            row["rc_lost_s"] = r(np.sum(dtf[af & (ff["manual_control_signal_lost"] > 0)]), 0); row["gcs_lost_s"] = r(np.sum(dtf[af & (ff["gcs_connection_lost"] > 0)]), 0)
        w = [txt for t, lvl, txt in msgs if t0 - 5e6 <= t <= t1 + 5e6 and lvl <= ord("4")]
        row["warnings"] = len(w); row["warning_text"] = " / ".join(sorted(set(re.sub(r"\s+", " ", x) for x in w))[:4])
        row["_t"] = (off + t0 / 1e6, off + t1 / 1e6) if np.isfinite(off) else None
        rows.append(row)
    return rows

# ---------------------------------------------------------------- .tlog
def from_tlog(path):
    from pymavlink import mavutil
    c = mavutil.mavlink_connection(path, dialect="common"); P = {}; X = {k: [] for k in
        ("hb", "hud", "gpi", "servo", "sys", "pwr", "vib", "gps", "press", "txt")}
    while True:
        m = c.recv_match(blocking=False)
        if m is None: break
        t = m.get_type(); ts = getattr(m, "_timestamp", 0.0)
        if t == "PARAM_VALUE": P[m.param_id] = m.param_value
        elif m.get_srcSystem() != 1: continue
        elif t == "HEARTBEAT" and m.get_srcComponent() == 1: X["hb"].append((ts, bool(m.base_mode & 128)))
        elif t == "VFR_HUD": X["hud"].append((ts, m.throttle / 100.0, m.climb))
        elif t == "GLOBAL_POSITION_INT": X["gpi"].append((ts, m.relative_alt / 1000.0))
        elif t == "SERVO_OUTPUT_RAW": X["servo"].append((ts, m.servo1_raw, m.servo2_raw, m.servo3_raw, m.servo4_raw))
        elif t == "SYS_STATUS": X["sys"].append((ts, m.voltage_battery / 1000.0, m.current_battery / 100.0))
        elif t == "POWER_STATUS": X["pwr"].append((ts, m.Vcc / 1000.0))
        elif t == "VIBRATION": X["vib"].append((ts, float(np.linalg.norm([m.vibration_x, m.vibration_y, m.vibration_z])), m.clipping_0 + m.clipping_1 + m.clipping_2))
        elif t == "GPS_RAW_INT": X["gps"].append((ts, m.satellites_visible, m.eph / 100.0))
        elif t == "SCALED_PRESSURE": X["press"].append((ts, m.temperature / 100.0))
        elif t == "STATUSTEXT" and m.severity <= 4: X["txt"].append((ts, m.text))
    A = {k: np.array(v, dtype=object if k == "txt" else float) for k, v in X.items()}
    if not len(A["hb"]): return []
    armed = A["hb"][:, 1] > 0; edges = np.flatnonzero(np.diff(np.r_[0, armed.astype(int), 0]))
    segs = [(A["hb"][a, 0], A["hb"][b - 1, 0]) for a, b in zip(edges[::2], edges[1::2]) if A["hb"][b - 1, 0] - A["hb"][a, 0] > 30]
    lo, hi = P.get("PWM_MAIN_MIN1", 1100.0), P.get("PWM_MAIN_MAX1", 1900.0)
    func = [int(P.get(f"PWM_MAIN_FUNC{i}", 100 + i)) for i in range(1, 5)]
    cfg = config_id(P) if (P and segs) else ""; rows = []
    for k, (t0, t1) in enumerate(segs):
        sel = lambda a: (a[:, 0] >= t0) & (a[:, 0] <= t1) if len(a) else np.array([], bool)
        alt = lambda t: np.interp(t, A["gpi"][:, 0], A["gpi"][:, 1]) if len(A["gpi"]) else np.full_like(t, np.nan)
        hov = lambda a: sel(a) & (a[:, 0] > t0 + 20) & (a[:, 0] < t1 - 20) & (alt(a[:, 0]) > 3)
        row = dict(source="tlog", file=os.path.basename(path), segment=k + 1, config=cfg, armed_min=r((t1 - t0) / 60, 2),
                   start_utc=dt.datetime.fromtimestamp(t0, UTC).strftime("%Y-%m-%d %H:%M:%S"), note="tlog: ground-station clock, ~1-4 Hz")
        if len(A["gpi"]): row["max_height_m"] = r(np.max(A["gpi"][sel(A["gpi"]), 1]), 1) if sel(A["gpi"]).any() else ""
        if len(A["hud"]):
            h = A["hud"]; hh = hov(h) & (np.abs(h[:, 2]) < 0.2); row["hover_thrust"] = r(med(h[hh, 1]))
        if len(A["sys"]):
            s = A["sys"]; hs = hov(s); row["batt_v_hover"] = r(med(s[hs, 1]), 2); row["batt_a_hover"] = r(med(s[hs, 2]), 1)
            row["batt_v_min"] = r(np.min(s[sel(s), 1]), 2) if sel(s).any() else ""
            row["hover_thrust_23v"] = r(thrust_at_23v(float(row["hover_thrust"] or np.nan), med(s[hs, 1]), float(P.get("THR_MDL_FAC", 0.0))))
        if len(A["servo"]):
            s = A["servo"]; hs = hov(s)
            if hs.sum():
                out = (np.median(s[hs, 1:5], axis=0) - lo) / (hi - lo); mm = np.full(4, np.nan)
                for o, fn in enumerate(func):
                    if 101 <= fn <= 104: mm[fn - 101] = out[o]
                for i in range(4): row[f"motor{i + 1}"] = r(mm[i])
                ys, ps, rs = splits(mm, P); row.update(yaw_split=r(ys), pitch_split=r(ps), roll_split=r(rs))
                row["motor_p99_hover"] = r(np.percentile((s[hs, 1:5] - lo) / (hi - lo), 99, axis=0).max())
        if len(A["pwr"]) and sel(A["pwr"]).any(): row["cube_5v_min"] = r(np.min(A["pwr"][sel(A["pwr"]), 1])); row["cube_5v_med"] = r(med(A["pwr"][sel(A["pwr"]), 1]))
        if len(A["vib"]) and hov(A["vib"]).any():
            v = A["vib"]; row["accel_vib_med"] = r(med(v[hov(v), 1]), 2); row["accel_vib_p95"] = r(pct(v[hov(v), 1], 95), 2)
            row["accel_clip"] = int(np.ptp(v[sel(v), 2])) if sel(v).any() else ""
        if len(A["gps"]) and sel(A["gps"]).any(): row["gps_sats_med"] = r(med(A["gps"][sel(A["gps"]), 1]), 0); row["gps_eph_p95"] = r(pct(A["gps"][sel(A["gps"]), 2], 95), 2)
        if len(A["press"]) and sel(A["press"]).any(): row["baro_temp_max"] = r(np.max(A["press"][sel(A["press"]), 1]), 1)
        w = [x[1] for x in X["txt"] if t0 - 5 <= x[0] <= t1 + 5]; row["warnings"] = len(w); row["warning_text"] = " / ".join(sorted(set(w))[:4])
        row["_t"] = (t0, t1); rows.append(row)
    return rows

# ---------------------------------------------------------------- Pi controller logs
def pi_sessions(paths):
    out = []
    for p in paths:
        lines = open(p, errors="replace").read().splitlines()
        step = next((m for m in (re.search(r"CLOCK_SYNC stepped system clock \+([\d.]+) s to GPS time \((\d{4}-\d\d-\d\d) .* -> (\d{4}-\d\d-\d\d) ", l) for l in lines) if m), None)
        if not step: continue
        seen, ev, ts = False, [], []
        for l in lines:
            mt = re.match(r"\[(\d\d):(\d\d):(\d\d)\|", l)
            if not mt: continue
            if "CLOCK_SYNC stepped" in l: seen = True
            t = dt.datetime.strptime(step.group(3 if seen else 2) + " " + ":".join(mt.groups()), "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC).timestamp()
            if not seen: t += float(step.group(1))
            ts.append(t)
            c = re.search(r"throttle flags changed: (\w+) -> (\w+) firmware_bits:(0x[0-9a-f]+) cpu_temp_c:([\d.]+)", l)
            if c: ev.append((t, c.group(2), float(c.group(4)), c.group(3)))
        out.append(dict(file=os.path.basename(p), t0=min(ts), t1=max(ts), ev=ev))
    return out

def attach_pi(rows, sessions):
    for row in rows:
        if not row.get("_t"): continue
        a, b = row["_t"]; S = [s for s in sessions if s["t0"] < b and s["t1"] > a]
        if not S: continue
        ev = [e for s in S for e in s["ev"] if a <= e[0] <= b]
        row["pi_uv_events"] = sum(1 for e in ev if "UNDERVOLTAGE" in e[1])
        row["pi_cpu_max"] = r(max((e[2] for e in ev), default=np.nan), 1)
        notes = []
        if any(int(e[3], 16) & 0x80008 for e in ev): notes.append("thermal limit bit set")
        if any(a < s["t1"] < b - 60 for s in S): notes.append(f"Pi log ends {((max(s['t1'] for s in S) - a) / 60):.1f} min after arming, before disarm")
        row["pi_note"] = "; ".join(notes)

# ---------------------------------------------------------------- history
def load_hist():
    return list(csv.DictReader(open(HIST))) if os.path.exists(HIST) else []

def save_hist(rows):
    os.makedirs(FH, exist_ok=True); rows.sort(key=lambda x: (x.get("start_utc", ""), x["source"]))
    with open(HIST, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore"); w.writeheader(); w.writerows(rows)

def cmd_ingest(a):
    files = []
    for p in a.paths:
        files += sorted(glob.glob(os.path.join(p, "**", "*.ulg"), recursive=True) + glob.glob(os.path.join(p, "**", "*.tlog"), recursive=True)) if os.path.isdir(p) else [p]
    pis = []
    for p in a.pi or []:
        pis += sorted(glob.glob(os.path.join(p, "**", "MavlinkTagController.log*"), recursive=True)) if os.path.isdir(p) else [p]
    sess = pi_sessions(pis); hist = load_hist()
    for f in files:
        rows = from_ulg(f) if f.endswith(".ulg") else from_tlog(f)
        attach_pi(rows, sess)
        for row in rows:
            if a.note: row["note"] = (row.get("note", "") + "; " + a.note).strip("; ")
            row.pop("_t", None); key = (row["source"], row["file"], str(row["segment"]))
            hist = [h for h in hist if (h["source"], h["file"], str(h["segment"])) != key] + [{k: str(row.get(k, "")) for k in COLS}]
            print(f"{row['source']} {row['file']} seg {row['segment']}: {row.get('start_utc')} armed {row.get('armed_min')} min, hover {row.get('hover_thrust')}, yaw split {row.get('yaw_split')}")
        if not rows: print(f"{os.path.basename(f)}: no armed segment over 30 s")
    save_hist(hist)

# ---------------------------------------------------------------- report
def fnum(x):
    try: return float(x)
    except (TypeError, ValueError): return np.nan

def cmd_report(a):
    hist = load_hist(); since, until = a.since, a.until or "9999"
    new = [h for h in hist if since <= h["start_utc"][:10] <= until]
    base = [h for h in hist if h["start_utc"][:10] < since]
    if not new: sys.exit("no flights in that range")
    cfgs = json.load(open(CONFIGS)) if os.path.exists(CONFIGS) else {}
    B = lambda k, src: med([fnum(h[k]) for h in base if h["source"] == src and np.isfinite(fnum(h[k]))])
    L = [f"# Flight health report, {since}" + (f" to {until}" if a.until else ""), "",
         f"Flights in range: {len(new)}. Baseline: {len(base)} earlier flight(s) in `testing/flight-health/history.csv` "
         f"(medians, same log source). Limits: `tools/analysis/flight_health.py`, `LIM`.", ""]
    flags = []
    for h in new:
        name = f"{h['start_utc'][:16]} UTC ({h['source']} {h['file']})"; F = lambda lvl, msg: flags.append((lvl, name, msg)); g = lambda k: fnum(h[k])
        for k, lab in (("yaw_split", "yaw (spin pairs)"), ("pitch_split", "pitch (front-back)"), ("roll_split", "roll (right-left)")):
            bk = B(k, h["source"]); was = (f"; baseline {bk:+.2f}" + (" (already beyond the limit in the baseline)" if abs(bk) >= LIM["split_warn"] else "")) if np.isfinite(bk) else "; no baseline"
            if abs(g(k)) >= LIM["split_alert"]: F("ALERT", f"motor imbalance, {lab}: {g(k):+.2f} (limit {LIM['split_alert']}){was}")
            elif abs(g(k)) >= LIM["split_warn"]: F("WARN", f"motor imbalance, {lab}: {g(k):+.2f} (limit {LIM['split_warn']}){was}")
        if g("motor_p99_hover") >= LIM["motor_hover_alert"]: F("ALERT", f"busiest motor at {g('motor_p99_hover'):.2f} in hover (99th percentile)")
        elif g("motor_p99_hover") >= LIM["motor_hover_warn"]: F("WARN", f"busiest motor at {g('motor_p99_hover'):.2f} in hover (99th percentile)")
        if g("hover_thrust_23v") >= LIM["hover_thrust_abs_warn"]: F("WARN", f"hover thrust {g('hover_thrust_23v'):.2f} at 23 V")
        bt = B("hover_thrust_23v", h["source"])
        if np.isfinite(bt) and g("hover_thrust_23v") - bt >= LIM["hover_thrust_rise_warn"]: F("WARN", f"hover thrust {g('hover_thrust_23v'):.3f} at 23 V, {g('hover_thrust_23v') - bt:+.3f} on baseline")
        bv = B("accel_vib_p95", h["source"])
        if np.isfinite(bv) and g("accel_vib_p95") >= LIM["vib_rise_warn"] * bv: F("WARN", f"vibration {g('accel_vib_p95'):.1f}, {g('accel_vib_p95') / bv:.1f}x baseline")
        if g("accel_clip") >= LIM["clip_warn"]: F("WARN", f"accelerometer clipping: {int(g('accel_clip'))} samples")
        if g("cube_5v_min") < LIM["cube5v_warn"]: F("WARN", f"Cube 5 V input fell to {g('cube_5v_min'):.2f} V")
        if g("imu_temp_max") >= LIM["imu_temp_warn"]: F("WARN", f"IMU temperature {g('imu_temp_max'):.0f} °C")
        if g("gps_sats_med") < LIM["gps_sats_warn"]: F("WARN", f"GPS satellites, median {g('gps_sats_med'):.0f}")
        if g("gps_eph_p95") >= LIM["gps_eph_warn"]: F("WARN", f"GPS horizontal accuracy {g('gps_eph_p95'):.1f} m (95th percentile)")
        bm = B("mah_per_min_hover", h["source"])
        if np.isfinite(bm) and g("mah_per_min_hover") >= (1 + LIM["mah_rise_warn"]) * bm: F("WARN", f"charge use {g('mah_per_min_hover'):.0f} mAh/min in hover, {g('mah_per_min_hover') / bm - 1:+.0%} on baseline")
        if g("failsafe_s") > 0: F("ALERT", f"failsafe active for {g('failsafe_s'):.0f} s")
        if g("rc_lost_s") > 0: F("ALERT", f"RC signal lost for {g('rc_lost_s'):.0f} s")
        if g("gcs_lost_s") > 0: F("WARN", f"ground-station link lost for {g('gcs_lost_s'):.0f} s")
        if "mission computer lost" in h["warning_text"]: F("ALERT", "PX4 reported the connection to the companion computer (the Pi) lost")
        if g("warnings") > 0: F("NOTE", f"{int(g('warnings'))} warning/error message(s): {h['warning_text']}")
        if g("pi_uv_events") > 0: F("ALERT", f"Pi under-voltage, {int(g('pi_uv_events'))} event(s)")
        if g("pi_cpu_max") >= LIM["pi_cpu_warn"]: F("WARN", f"Pi CPU {g('pi_cpu_max'):.0f} °C")
        if h.get("pi_note"): F("ALERT" if "before disarm" in h["pi_note"] else "WARN", "Pi: " + h["pi_note"])
        prev = [b for b in base if b["source"] == h["source"] and b["config"]]
        if prev and h["config"] and h["config"] != prev[-1]["config"]:
            c0, c1 = cfgs.get(prev[-1]["config"], {}), cfgs.get(h["config"], {})
            F("NOTE", "configuration changed since the last baseline flight (comparisons across it are approximate): " + ", ".join(f"{k} {c0.get(k)}→{c1.get(k)}" for k in sorted(set(c0) | set(c1)) if c0.get(k) != c1.get(k)))
    order = {"ALERT": 0, "WARN": 1, "NOTE": 2}; flags.sort(key=lambda x: (order[x[0]], x[1]))
    L += ["## Flags", ""] + ([f"- **{l}** {n}: {m}" for l, n, m in flags] or ["- None."]) + [""]
    if os.path.exists(EVENTS):
        last = max((b["start_utc"][:10] for b in base), default="0000")
        upto = max(h["start_utc"][:10] for h in new); ev = [e for e in csv.DictReader(open(EVENTS)) if last <= e["date"] <= upto]
        if ev:
            L += ["## Changes to the aircraft since the last baseline flight", "",
                  "From `testing/flight-health/events.csv`. Check each expected effect against the flags and the table.", ""]
            L += [f"- **{e['date']}** {e['event']}. Expected: {e['expected_effect']}." for e in ev] + [""]
    show = [("armed_min", "Armed (min)", 1), ("hover_thrust", "Hover thrust", 3), ("hover_thrust_23v", "Hover thrust at 23 V", 3),
            ("batt_v_hover", "Battery in hover (V)", 2), ("motor1", "Motor 1", 2), ("motor2", "Motor 2", 2), ("motor3", "Motor 3", 2), ("motor4", "Motor 4", 2),
            ("yaw_split", "Yaw split", 2), ("pitch_split", "Pitch split", 2), ("roll_split", "Roll split", 2), ("motor_p99_hover", "Busiest motor, p99", 2),
            ("accel_vib_p95", "Vibration p95", 1), ("accel_clip", "Clipping", 0), ("cube_5v_min", "Cube 5 V min", 2), ("imu_temp_max", "IMU max °C", 1),
            ("gps_sats_med", "GPS sats", 0), ("mah_per_min_hover", "mAh/min hover", 0), ("pi_uv_events", "Pi under-voltage", 0), ("pi_cpu_max", "Pi CPU °C", 1)]
    for src in sorted({h["source"] for h in new}):
        N = [h for h in new if h["source"] == src]
        L += [f"## Flights ({src})", "", "| Metric | Baseline | " + " | ".join(h["start_utc"][5:16] for h in N) + " |", "|---|---|" + "---|" * len(N)]
        for k, lab, d in show:
            fm = lambda x: "" if not np.isfinite(x) else f"{x:.{d}f}"
            L.append(f"| {lab} | {fm(B(k, src))} | " + " | ".join(fm(fnum(h[k])) for h in N) + " |")
        L.append("")
    L += ["Yaw split = mean of the counter-clockwise motors minus the clockwise ones; pitch = front minus back; roll = right minus left. "
          "Hover thrust at 23 V corrects for battery voltage with PX4's thrust model (approximate).", ""]
    txt = "\n".join(L); print(txt)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); open(a.out, "w").write(txt + "\n")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest="cmd", required=True)
    i = sp.add_parser("ingest"); i.add_argument("paths", nargs="+"); i.add_argument("--pi", nargs="*"); i.add_argument("--note")
    p = sp.add_parser("report"); p.add_argument("--since", required=True); p.add_argument("--until"); p.add_argument("--out")
    a = ap.parse_args(); (cmd_ingest if a.cmd == "ingest" else cmd_report)(a)
