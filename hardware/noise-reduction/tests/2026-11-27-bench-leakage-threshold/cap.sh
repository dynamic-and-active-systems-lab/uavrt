# cap.sh: one command to record from whichever Airspy is plugged in, with the drone's settings.
# Written 2026-11-27 for the bench leakage and level checks (UAV-RT noise-reduction work).
#
# Use (zsh or bash on the Mac):
#   source "/Users/mws22/Library/CloudStorage/OneDrive-NorthernArizonaUniversity/FLIGHT_TESTING_DATA/2026-11-27-Bench_Leakage_and_Levels/cap.sh"
#   capwho                          # which radio is connected
#   cap <name> "<note>" [seconds]   # record (default 10 s) to <name>_<radio>.raw in this folder
#
# Plug in ONE radio at a time. Settings match MavlinkTagController2/controller/CommandHandler.cpp:
#   HF+  : airspyhf_rx -f <tag+0.010 MHz> -a 768000 -g off -m on -t 0   (AGC off, preamp on, 0 dB attenuator;
#          tuned 10 kHz high like the drone, so the tag sits at -10 kHz in the capture)
#   Mini : airspy_rx -f <tag MHz> -a 3000000 -h 21 -t 0                 (gain setting 21, float32 IQ)
# Both write complex float32 IQ (8 bytes per sample). Every run appends to log.txt: UTC time, radio,
# serial number, the exact command, and your note; the radio's console output goes to <name>_<radio>.console.txt.

CAP_DIR="/Users/mws22/Library/CloudStorage/OneDrive-NorthernArizonaUniversity/FLIGHT_TESTING_DATA/2026-11-27-Bench_Leakage_and_Levels"
CAP_TAG_MHZ="160.172"

capwho() {
  local hf mini
  hf=$(airspyhf_info 2>&1 | grep -E "^S/N:|[Ss]erial" | head -1 | sed 's/.*: *//')
  mini=$(airspy_info 2>&1 | grep -i "serial number" | head -1 | sed 's/.*: *//')
  if [ -n "$hf" ] && [ -n "$mini" ]; then echo "both $hf $mini"; return 2; fi
  if [ -n "$hf" ]; then echo "hf $hf"; return 0; fi
  if [ -n "$mini" ]; then echo "mini $mini"; return 0; fi
  echo "none"; return 1
}

cap() {
  local name="$1" note="$2" secs="${3:-10}" who radio serial cmd file
  if [ -z "$name" ]; then echo "usage: cap <name> \"<note>\" [seconds]"; return 1; fi
  who=$(capwho); case "$who" in
    both*) echo "Both radios are plugged in ($who). Unplug one."; return 2;;
    none)  echo "No Airspy found. Check the USB cable."; return 1;;
  esac
  radio=${who%% *}; serial=${who#* }
  file="$CAP_DIR/${name}_${radio}.raw"
  if [ -e "$file" ]; then echo "$file already exists; pick a new name."; return 3; fi
  if [ "$radio" = "hf" ]; then
    cmd="airspyhf_rx -f $(awk "BEGIN{printf \"%.6f\", $CAP_TAG_MHZ+0.010}") -a 768000 -g off -m on -t 0 -n $((secs*768000)) -r $file"
  else
    cmd="airspy_rx -f $CAP_TAG_MHZ -a 3000000 -h 21 -t 0 -n $((secs*3000000)) -r $file"
  fi
  echo "$(date -u +%FT%TZ) START ${name}_${radio} | radio=$radio serial=$serial secs=$secs | $note | $cmd" >> "$CAP_DIR/log.txt"
  echo "Recording $secs s from the $radio ($serial) -> $(basename "$file")"
  eval "$cmd" 2>&1 | tee "$CAP_DIR/${name}_${radio}.console.txt"
  echo "$(date -u +%FT%TZ) END   ${name}_${radio} | $(ls -l "$file" 2>/dev/null | awk '{print $5}') bytes" >> "$CAP_DIR/log.txt"
}
