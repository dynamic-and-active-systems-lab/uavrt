# Drone Pi 5 troubleshooting notes (Oct 2026)

Findings from debugging MavlinkTagController2 (Raspberry Pi 5 on the drone) and TagTracker (UniRC Pro 7), Oct 30, 2026.

## 1. Red controller bar in TagTracker after updating MavlinkTagController2

**Symptom:** After `git pull --recurse-submodules`, `make`, `./setup_venv.sh` and `make test` (all passing), TagTracker shows a red controller bar. No protocol-mismatch popup appears.

**Cause:** Commit `b69e0a3` (Oct 15, 2026) moved controller auto-start from an `@reboot` crontab entry (`crontab-start-controller.sh`) to a systemd service (`mavlink-tag-controller.service`) and deleted the old script. Building alone does not change how the controller starts, so cron kept calling a script that no longer existed and the controller never started at boot.

**Fix:** Rerun the setup script after any update that changes `setup/`:

```bash
bash ~/repos/MavlinkTagController2/setup/install.sh
sudo reboot
```

Then check:

```bash
crontab -l                                  # no @reboot controller line
systemctl status mavlink-tag-controller     # active (running)
pgrep -a MavlinkTag                         # exactly one process
tail -n 40 ~/MavlinkTagController.log
```

Notes:
- `install.sh` also re-applies other Pi settings (UTC timezone, serial port config, VNC, desktop autologin).
- The service is `Restart=no`. If the controller crashes it stays down until reboot; the exit reason is appended to `~/MavlinkTagController.log`.
- Both sides must be on tunnel protocol v9 (Oct 24, 2026 or later). A mismatch shows a "Controller protocol mismatch" popup in TagTracker.
- An **orange** bar means heartbeats are arriving but the Pi reports under-voltage or thermal throttling (`vcgencmd get_throttled`).

## 2. Slow boot, black screen, "hung" reboots (microSD stalls)

**Symptoms:**
- Boot takes about 1–2 minutes.
- The monitor shows a black screen with a blinking cursor, or a black desktop with only a mouse pointer (labwc running without the taskbar or wallpaper).
- The Pi appears hung and gets power-cycled, but heartbeats are still reaching TagTracker.
- Last field season: boot times grew worse over the deployment; a new SD card fixed it temporarily.

**Cause:** The Pi 5's SD command queueing (CQE) caused the microSD card to stall for about 30 s at a time. The kernel logs `mmc0: Card stuck being busy! __mmc_poll_for_busy`. During a stall, anything that needs disk I/O freezes, while already-running processes (including the controller) keep going. Desktop startup programs time out (`could not connect to wayland server` in `~/.xsession-errors.old`).

**Fix:** Disable SD command queueing. Add this to `/boot/firmware/config.txt` under an `[all]` section, then reboot:

```
dtparam=sd_cqe=off
```

Result: boot went from 1 min 48 s to 47 s, `CQHCI` no longer appears in the kernel log, and there are no stuck-busy errors.

**Check for recurrence:**

```bash
journalctl -k --no-pager | grep -i stuck    # any boot
systemd-analyze                             # boot time
```

### Supporting changes made on the Pi

- **Persistent journal.** Raspberry Pi OS keeps the journal in RAM by default (`/usr/lib/systemd/journald.conf.d/40-rpi-volatile-storage.conf`), so logs vanish on power loss. Overridden with:

  ```bash
  sudo mkdir -p /etc/systemd/journald.conf.d
  printf '[Journal]\nStorage=persistent\n' | sudo tee /etc/systemd/journald.conf.d/99-persistent.conf
  ```

- **Useful diagnostics.** `journalctl -b -o short-monotonic` gives time since boot, which is unaffected by the clock jump when time sync or GPS sets the clock. `journalctl --list-boots` and `journalctl -b -1` show earlier boots.

### Field recommendations

- Every battery swap is a hard power cut. Use `sudo poweroff` before pulling power when possible.
- Run `sudo fstrim -v /` occasionally. The weekly timer rarely fires on the drone.
- Consider NVMe boot (PCIe HAT) for future deployments. It is more robust than microSD under heavy writes and repeated power cuts.
- `NetworkManager-wait-online` adds about 35 s to boot when no network is present. It does not delay the controller.
