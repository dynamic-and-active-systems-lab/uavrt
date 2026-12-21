#!/usr/bin/env bash
#
# VM half of the flight simulation rig. Runs inside the Parallels VM.
# Normally not run by hand: tools/sim/sim_rig.sh on the Mac copies it to
# ~/uavrt-rig/bin/ in the VM and calls it over ssh.
#
#   sim_rig_vm.sh start [preset]   start PX4 SITL and the tag controller
#   sim_rig_vm.sh start external [scenario]
#                                  the same with uavrt_sim's injector as the IQ source
#   sim_rig_vm.sh stop             stop everything, and every process it spawned
#   sim_rig_vm.sh status           report what is actually running
#   sim_rig_vm.sh logs [px4|controller|injector] [lines]
#
# The rig lives in ~/uavrt-rig:
#   repos/MavlinkTagController2  controller checkout the rig runs (built there)
#   repos/uavrt_detection        symlink to ~/repos/uavrt_detection
#   repos/uavrt_sim              uavrt_sim checkout with its .venv (external only)
#   px4/                         PX4 working directory (parameters, .ulg logs)
#   logs/<start time>/           px4.log and controller.log for each start
#   Logs/                        the controller's own logs (it writes to $HOME/Logs)
#
# The controller is run with HOME=~/uavrt-rig. It builds every path it spawns
# from $HOME/repos/..., so this makes it use the rig's checkout, leaves
# ~/repos/MavlinkTagController2 untouched, and confines its log pruning to
# the rig's own Logs folder.
#
# external: MavlinkTagController2 --simulator external (task w1-6's option,
# branch external-iq-source) runs the decimator and detectors but not Don's
# iq_simulator.py; uavrt_sim's SITL injector publishes the IQ instead, from its
# link model, the scenario's tag and the drone's pose. The rig then also
#   - puts PX4's home at the scenario's take-off point (its site's reference
#     point, at the elevation model's ground height there);
#   - gives the injector its own PX4 MAVLink stream: UDP 14590 -> 14591,
#     onboard mode, forwarding on, position and attitude at 50 Hz;
#   - opens a second ground-station link on UDP 18590 for the scripted ground
#     station (python -m uavrt_sim.sitl gcs), so it works while TagTracker holds
#     18570. PX4 allows six MAVLink instances and SIH starts five, so the
#     camera-payload link (UDP 14280), unused in SIH, is stopped to make room;
#   - writes the injector's truth log and detection events to
#     logs/<start time>/injector/.
# One-time setup for external, besides the controller branch:
#   git clone https://github.com/dynamic-and-active-systems-lab/uavrt_sim ~/uavrt-rig/repos/uavrt_sim
#   cd ~/uavrt-rig/repos/uavrt_sim && python3.12 -m venv .venv && .venv/bin/pip install -e . pyzmq pymavlink
#   and the scenario's elevation tiles in ~/uavrt_sim_data (uavrt_sim's docs/INTERFACES.md, section 7).

set -uo pipefail

RIG="$HOME/uavrt-rig"
MTC="$RIG/repos/MavlinkTagController2"
PX4_BUILD="$HOME/repos/PX4-Autopilot/build/px4_sitl_default"
PX4_DIR="$RIG/px4"
LOG_ROOT="$RIG/logs"

PX4_SESSION="rig-px4"
CTL_SESSION="rig-controller"
INJ_SESSION="rig-injector"

SIM="$RIG/repos/uavrt_sim"
SIM_PY="$SIM/.venv/bin/python"
DEFAULT_SCENARIO="scenarios/sitl-graythwaite.yaml"   # relative to $SIM

# Flagstaff, as in Michael's Gazebo runs.
HOME_LAT=35.178148
HOME_LON=-111.656720
HOME_ALT=2100

# numpy's OpenBLAS picks SME kernels on the M4, which fault inside the VM
# ("Illegal instruction"). Force the plain ARMv8 kernels.
export OPENBLAS_CORETYPE=ARMV8

# Signal levels the controller understands, then iq_simulator scenarios that
# only apply when no tag has been uploaded (TagTracker always uploads tags).
LEVEL_PRESETS="strong moderate marginal below-marginal silent competing power-line"
SCENARIO_PRESETS="weak noise-only two-tags distant dropout gap rate-switch"

die() { echo "error: $*" >&2; exit 1; }

has_session() { tmux has-session -t "=$1" 2>/dev/null; }

# The rig's px4: the one whose working directory is the rig's.
px4_pid() {
    local pid
    for pid in $(pgrep -x px4 2>/dev/null); do
        [ "$(readlink "/proc/$pid/cwd" 2>/dev/null)" = "$PX4_DIR" ] && echo "$pid"
    done
}

# The rig's controller: the one running from the rig's checkout.
# (The kernel truncates process names to 15 characters.)
controller_pid() {
    local pid
    for pid in $(pgrep '^MavlinkTagContr' 2>/dev/null); do
        grep -a -q "$MTC/" "/proc/$pid/cmdline" 2>/dev/null && echo "$pid"
    done
}

# Every live process belonging to the rig: px4, the controller, and whatever
# the controller spawned (simulator, decimator, detectors), which all run from
# the rig's checkout. tmux itself is excluded: its server keeps the command
# line of the new-session that started it, and killing it would take every
# other tmux session on the VM with it.
rig_pids() {
    px4_pid
    local pid
    for pid in $(pgrep -f "$MTC/|$RIG/repos/uavrt_detection/|$SIM/" 2>/dev/null); do
        [ "$pid" = "$$" ] && continue
        case "$(cat "/proc/$pid/comm" 2>/dev/null)" in tmux*) continue ;; esac
        echo "$pid"
    done
}

# PX4 or controller processes that are not the rig's. They would be holding
# the MAVLink ports the rig needs.
foreign_pids() {
    local pid
    for pid in $(pgrep -x px4 2>/dev/null); do
        [ "$(readlink "/proc/$pid/cwd" 2>/dev/null)" = "$PX4_DIR" ] || echo "$pid"
    done
    for pid in $(pgrep '^MavlinkTagContr' 2>/dev/null); do
        grep -a -q "$MTC/" "/proc/$pid/cmdline" 2>/dev/null || echo "$pid"
    done
}

udp_bound() { ss -Hlun "sport = :$1" 2>/dev/null | grep -q .; }

current_log_dir() { readlink -f "$LOG_ROOT/latest" 2>/dev/null; }

# PX4 SITL writes roughly 700 MB of flight log per hour and the VM's disk is
# small. Keep the newest ten.
prune_px4_logs() {
    [ -d "$PX4_DIR/log" ] || return 0
    find "$PX4_DIR/log" -name '*.ulg' -printf '%T@ %p\n' | sort -rn | tail -n +11 | cut -d' ' -f2- \
        | while read -r f; do rm -f "$f"; done
    find "$PX4_DIR/log" -mindepth 1 -type d -empty -delete
}

check_prereqs() {
    command -v tmux >/dev/null || die "tmux is not installed (sudo apt install tmux)"
    [ -x "$PX4_BUILD/bin/px4" ] || die "PX4 SITL not built: $PX4_BUILD/bin/px4 missing"
    [ -x "$MTC/build/controller/MavlinkTagController2" ] || die "controller not built in $MTC (run: cd $MTC && make controller decimator)"
    [ -x "$MTC/build/decimator/airspyhf_decimator" ] || die "decimator not built in $MTC (run: cd $MTC && make decimator)"
    [ -x "$MTC/.venv/bin/python3" ] || die "no Python environment in $MTC (run: cd $MTC && ./setup_venv.sh)"
    "$MTC/.venv/bin/python3" -c 'import numpy, scipy, zmq' 2>/dev/null \
        || die "the rig's Python environment cannot import numpy, scipy and zmq"
}

# What external needs beyond check_prereqs: a controller with the option, the
# injector's checkout and environment, and the scenario.
check_external_prereqs() {
    local scenario="$1"
    grep -q -a "Waiting for external IQ" "$MTC/build/controller/MavlinkTagController2" \
        || die "the rig's controller has no --simulator external. Build task w1-6's branch external-iq-source in $MTC (git fetch it, git checkout it, make controller decimator)"
    [ -x "$SIM_PY" ] || die "no uavrt_sim environment at $SIM_PY (see the one-time setup at the top of this script)"
    "$SIM_PY" -c 'import uavrt_sim.sitl.live, zmq, pymavlink' 2>/dev/null \
        || die "uavrt_sim's environment cannot import the injector, pyzmq and pymavlink (pip install -e $SIM pyzmq pymavlink)"
    (cd "$SIM" && [ -f "$scenario" ]) || die "no scenario $scenario (relative to $SIM, or absolute)"
}

# Start one more PX4 MAVLink instance, unless its port is already bound.
px4_mavlink() {
    local port="$1"; shift
    udp_bound "$port" && return 0
    (cd "$PX4_DIR" && "$PX4_BUILD/bin/px4-mavlink" "$@") >/dev/null 2>&1
}

cmd_start() {
    local preset="${1:-strong}" scenario="${2:-}"
    case " $LEVEL_PRESETS $SCENARIO_PRESETS external " in
        *" $preset "*) ;;
        *) die "unknown preset '$preset'. Signal levels: $LEVEL_PRESETS. Scenarios (used only with no tags uploaded): $SCENARIO_PRESETS. Or external [scenario], for uavrt_sim's injector" ;;
    esac
    check_prereqs
    local mode="$preset"
    if [ "$preset" = external ]; then
        scenario="${scenario:-$DEFAULT_SCENARIO}"
        check_external_prereqs "$scenario"
        mode="external $scenario"
        local home
        home=$(cd "$SIM" && "$SIM_PY" -m uavrt_sim.sitl home "$scenario" 2>/dev/null | tail -1)
        read -r HOME_LAT HOME_LON HOME_ALT <<< "$home"
        [ -n "${HOME_ALT:-}" ] || die "could not work out PX4's home from $scenario: run $SIM_PY -m uavrt_sim.sitl home $scenario in $SIM to see why"
    elif [ -n "$scenario" ]; then
        die "only external takes a scenario"
    fi

    local foreign
    foreign=$(foreign_pids | sort -u | tr '\n' ' ')
    [ -z "$foreign" ] || die "another PX4 or controller is already running outside the rig (pids: $foreign). Stop it first; it holds the MAVLink ports."

    if has_session "$CTL_SESSION"; then
        local running
        running=$(cat "$RIG/preset" 2>/dev/null)
        if [ "$running" != "$mode" ]; then
            die "the rig is already running with preset '$running'. Stop it first to change preset."
        fi
    fi
    if has_session "$PX4_SESSION" && [ -f "$RIG/px4_home" ] \
        && [ "$(cat "$RIG/px4_home")" != "$HOME_LAT $HOME_LON $HOME_ALT" ]; then
        die "PX4 is running with its home at $(cat "$RIG/px4_home"), not $HOME_LAT $HOME_LON $HOME_ALT. Stop the rig first."
    fi

    local logdir
    if has_session "$PX4_SESSION" || has_session "$CTL_SESSION"; then
        logdir=$(current_log_dir)
    fi
    if [ -z "${logdir:-}" ] || [ ! -d "$logdir" ]; then
        logdir="$LOG_ROOT/$(date -u +%Y-%m-%dT%H-%M-%SZ)"
        mkdir -p "$logdir"
        ln -sfn "$logdir" "$LOG_ROOT/latest"
    fi

    if has_session "$PX4_SESSION"; then
        echo "PX4 SITL already running (tmux session $PX4_SESSION)"
    else
        prune_px4_logs
        # -w keeps PX4's parameters and flight logs in the rig's own directory
        # rather than the build's rootfs, which Michael's Gazebo runs use.
        mkdir -p "$PX4_DIR"
        echo "$HOME_LAT $HOME_LON $HOME_ALT" > "$RIG/px4_home"
        tmux new-session -d -s "$PX4_SESSION" -c "$PX4_DIR" \
            "env PX4_SIM_MODEL=sihsim_quadx PX4_SIMULATOR=sihsim \
                 PX4_HOME_LAT=$HOME_LAT PX4_HOME_LON=$HOME_LON PX4_HOME_ALT=$HOME_ALT \
                 $PX4_BUILD/bin/px4 -w $PX4_DIR $PX4_BUILD/etc 2>&1 | tee -a $logdir/px4.log"
        echo "PX4 SITL starting (tmux session $PX4_SESSION)"
    fi

    # The controller exits if it cannot bind, and waits forever for a
    # heartbeat that never comes if PX4 is not up, so wait for PX4's onboard port.
    local i
    for i in $(seq 1 60); do
        udp_bound 14580 && break
        has_session "$PX4_SESSION" || die "PX4 exited during startup. Last lines of $logdir/px4.log:
$(tail -15 "$logdir/px4.log")"
        sleep 0.5
    done
    udp_bound 14580 || die "PX4 did not open its onboard MAVLink port 14580 within 30 s. See $logdir/px4.log"

    if [ "$preset" = external ]; then
        px4_mavlink 18590 stop -u 14280
        px4_mavlink 18590 start -u 18590 -r 400000 -f
        if ! udp_bound 14590; then
            px4_mavlink 14590 start -u 14590 -r 400000 -f -m onboard -o 14591
            (cd "$PX4_DIR" && "$PX4_BUILD/bin/px4-mavlink" stream -u 14590 -s ATTITUDE -r 50 \
                && "$PX4_BUILD/bin/px4-mavlink" stream -u 14590 -s GLOBAL_POSITION_INT -r 50) >/dev/null 2>&1
        fi
        udp_bound 14590 || die "PX4 did not open the injector's MAVLink port 14590. See $logdir/px4.log"
        if has_session "$INJ_SESSION"; then
            echo "Injector already running (tmux session $INJ_SESSION)"
        else
            ss -Hltn "sport = :5555" 2>/dev/null | grep -q . \
                && die "something already holds TCP port 5555 (another IQ publisher): $(ss -Hltnp 'sport = :5555' 2>/dev/null)"
            tmux new-session -d -s "$INJ_SESSION" -c "$SIM" \
                "env OPENBLAS_CORETYPE=ARMV8 $SIM_PY -m uavrt_sim.sitl run $scenario --out $logdir/injector \
                     2>&1 | tee -a $logdir/injector.log"
            echo "Injector starting (tmux session $INJ_SESSION, scenario $scenario)"
            for i in $(seq 1 120); do
                grep -q 'publishing on' "$logdir/injector.log" 2>/dev/null && break
                has_session "$INJ_SESSION" || die "the injector exited during startup. Last lines of $logdir/injector.log:
$(tail -15 "$logdir/injector.log")"
                sleep 0.5
            done
            grep -q 'publishing on' "$logdir/injector.log" 2>/dev/null \
                || die "the injector did not start publishing within 60 s. See $logdir/injector.log"
        fi
    fi

    if has_session "$CTL_SESSION"; then
        echo "Controller already running (tmux session $CTL_SESSION, preset $preset)"
    else
        echo "$mode" > "$RIG/preset"
        tmux new-session -d -s "$CTL_SESSION" -c "$MTC" \
            "env HOME=$RIG OPENBLAS_CORETYPE=ARMV8 \
                 $MTC/build/controller/MavlinkTagController2 --simulator $preset udp://127.0.0.1:14540 \
                 2>&1 | tee -a $logdir/controller.log"
        echo "Controller starting (tmux session $CTL_SESSION, preset $preset)"
    fi

    for i in $(seq 1 20); do
        grep -q 'Found autopilot' "$logdir/controller.log" 2>/dev/null && break
        has_session "$CTL_SESSION" || die "the controller exited during startup. Last lines of $logdir/controller.log:
$(tail -15 "$logdir/controller.log")"
        sleep 0.5
    done
    echo
    cmd_status
}

# Ask a process to stop, then insist after the given number of seconds.
stop_session() {
    local session="$1" graceful_keys="$2" wait_s="$3"
    has_session "$session" || return 0
    # "=name:" is the exact-match form send-keys accepts; bare "=name" is not.
    tmux send-keys -t "=$session:" $graceful_keys 2>/dev/null
    local i
    for i in $(seq 1 $((wait_s * 2))); do
        has_session "$session" || return 0
        sleep 0.5
    done
    echo "$session did not exit within $wait_s s; killing it" >&2
    tmux kill-session -t "=$session" 2>/dev/null
}

cmd_stop() {
    local had=0
    has_session "$CTL_SESSION" && had=1
    has_session "$PX4_SESSION" && had=1
    has_session "$INJ_SESSION" && had=1

    # The injector first: it closes its truth log on Ctrl-C.
    stop_session "$INJ_SESSION" C-c 5
    stop_session "$CTL_SESSION" C-c 5
    # PX4 logs everything from boot, a few hundred MB an hour, and flushes
    # it on shutdown; killing it early would truncate the flight log.
    stop_session "$PX4_SESSION" "shutdown Enter" 20

    # Anything the controller spawned that outlived it.
    local pids i
    for i in 1 2 3; do
        pids=$(rig_pids | sort -u | tr '\n' ' ')
        [ -z "$pids" ] && break
        if [ "$i" -lt 3 ]; then kill $pids 2>/dev/null; else kill -9 $pids 2>/dev/null; fi
        sleep 1
    done
    pids=$(rig_pids | sort -u | tr '\n' ' ')
    rm -f "$RIG/preset" "$RIG/px4_home"

    if [ -n "$pids" ]; then
        echo "error: these rig processes survived kill -9: $pids" >&2
        ps -o pid,args -p ${pids// /,} >&2
        exit 1
    fi
    if [ "$had" = 1 ]; then
        echo "Rig stopped. Nothing left running."
    else
        echo "Rig was not running. Nothing left running."
    fi
    local logdir
    logdir=$(current_log_dir)
    [ -n "$logdir" ] && echo "Logs from the last run: $logdir"
}

cmd_status() {
    local logdir pid
    logdir=$(current_log_dir)

    echo "PX4 SITL:"
    if has_session "$PX4_SESSION"; then
        pid=$(px4_pid | head -1)
        if [ -n "$pid" ]; then
            echo "  running, pid $pid, tmux session $PX4_SESSION"
        else
            echo "  tmux session $PX4_SESSION exists but no px4 process is running in it"
        fi
    else
        echo "  not running"
    fi
    local port
    for port in 18570 14580; do
        if udp_bound "$port"; then
            echo "  UDP $port bound$([ $port = 18570 ] && echo ' (GCS link; broadcasts to port 14550 on the LAN until a ground station answers)' || echo ' (onboard link, the controller talks to it from 14540)')"
        else
            echo "  UDP $port NOT bound"
        fi
    done

    if [ -n "$(px4_pid)" ]; then
        # PX4's client commands print into its own shell, not back to the
        # caller, so ask in the shell and read the pane. "GCS heartbeat valid"
        # only appears while a ground station's heartbeats are current.
        tmux send-keys -t "=$PX4_SESSION:" "mavlink status" Enter 2>/dev/null
        sleep 1
        local link
        link=$(tmux capture-pane -p -J -t "=$PX4_SESSION:" -S -300 2>/dev/null \
            | awk '/^instance #0/{b=""; f=1} /^instance #1/{f=0} f{b=b $0 "\n"} END{printf "%s", b}')
        if echo "$link" | grep -q 'GCS heartbeat valid'; then
            echo "  a ground station is connected now, at $(echo "$link" | awk '/partner IP/{print $3}')"
        else
            echo "  no ground station on the GCS link right now"
        fi
    fi

    echo "Tag controller:"
    if has_session "$CTL_SESSION"; then
        pid=$(controller_pid | head -1)
        if [ -n "$pid" ]; then
            echo "  running, pid $pid, tmux session $CTL_SESSION, preset $(cat "$RIG/preset" 2>/dev/null)"
            echo "  commit $(git -C "$MTC" log -1 --format='%h %cs %s' 2>/dev/null)"
            local log="$logdir/controller.log"
            if grep -q 'Found autopilot' "$log" 2>/dev/null; then
                echo "  has heard the autopilot"
            else
                echo "  has NOT heard the autopilot yet"
            fi
            # Heartbeats to the ground station start once the controller has
            # seen a GCS, so this is the line that means TagTracker is on the link.
            if grep -q 'Found gcs' "$log" 2>/dev/null; then
                echo "  has seen a ground station since it started, and sends it tag controller heartbeats"
            else
                echo "  has not seen a ground station since it started"
            fi
        else
            echo "  tmux session $CTL_SESSION exists but the controller process is not running"
        fi
    else
        echo "  not running"
    fi

    if has_session "$INJ_SESSION" || udp_bound 14590; then
        echo "uavrt_sim injector (external):"
        if has_session "$INJ_SESSION"; then
            pid=$(pgrep -f "$SIM_PY -m uavrt_sim.sitl run" | head -1)
            echo "  ${pid:+running, pid $pid, }tmux session $INJ_SESSION, $(cat "$RIG/preset" 2>/dev/null)"
            if [ -n "$logdir" ] && [ -f "$logdir/injector/truth.csv" ]; then
                echo "  $(grep -vc '^#' "$logdir/injector/truth.csv" | awk '{print $1 - 1}') pulses in $logdir/injector/truth.csv"
                echo "  last detection event: $(tail -1 "$logdir/injector/detection_events.jsonl" 2>/dev/null | cut -c1-160)"
            fi
        else
            echo "  not running"
        fi
        for port in 14590 18590; do
            if udp_bound "$port"; then
                echo "  UDP $port bound$([ $port = 14590 ] && echo " (the injector's PX4 stream, to 14591)" || echo " (second ground-station link, for python -m uavrt_sim.sitl gcs)")"
            else
                echo "  UDP $port NOT bound"
            fi
        done
    fi

    echo "Detection pipeline (runs only between start and stop detection):"
    local found=0 p
    for p in $(rig_pids); do
        case "$(tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null)" in
            *iq_simulator.py*)     echo "  IQ simulator, pid $p"; found=1 ;;
            *airspyhf_decimator*)  echo "  decimator, pid $p"; found=1 ;;
            *pulse_detector.py*)   echo "  Python detector, pid $p"; found=1 ;;
            *uavrt_detection/uavrt_detection*) echo "  uavrt_detection (C++ detector), pid $p"; found=1 ;;
        esac
    done
    [ "$found" = 1 ] || echo "  idle"

    local stray
    stray=$(foreign_pids | sort -u | tr '\n' ' ')
    [ -z "$stray" ] || echo "Warning: PX4 or controller processes outside the rig: $stray"

    [ -n "$logdir" ] && echo "Logs: $logdir (controller's own logs under $RIG/Logs)"
    echo "VM disk: $(df -h --output=avail "$HOME" | tail -1 | tr -d ' ') free; PX4 flight logs use $(du -sh "$PX4_DIR/log" 2>/dev/null | cut -f1)"
    return 0
}

cmd_logs() {
    local which="${1:-controller}" lines="${2:-40}" logdir
    logdir=$(current_log_dir)
    [ -n "$logdir" ] || die "no rig logs yet"
    case "$which" in
        px4|controller|injector) tail -n "$lines" "$logdir/$which.log" ;;
        *) die "logs takes px4, controller or injector" ;;
    esac
}

case "${1:-}" in
    start)  shift; cmd_start "$@" ;;
    stop)   cmd_stop ;;
    status) cmd_status ;;
    logs)   shift; cmd_logs "$@" ;;
    *)      sed -n '3,14p' "$0"; exit 2 ;;
esac
