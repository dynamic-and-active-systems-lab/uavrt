#!/usr/bin/env bash
#
# One line per UAV-RT component repository: branch, position against GitHub, local changes, and
# whether the checked-out commit is the one versions.yaml records as known-good ("verified").
# Optionally lists what the drone's Pi has checked out, so the three can be compared.
#
#   tools/components_status.sh              fetch every component first, then report
#   tools/components_status.sh --no-fetch   report from the last fetch (fast, offline)
#   tools/components_status.sh --pi [host]  also list the Pi's clones in ~/repos over ssh
#                                           (host defaults to $UAVRT_PI, else pi@192.168.0.100)
#
# Run it from the Mac before a test series and after pulling. Reading it:
#   behind N   GitHub has N commits you have not pulled (on the remote's default branch)
#   ahead N    you have N commits GitHub does not (unpushed work)
#   dirty      tracked files changed; untracked files are counted separately
#   pin        = when HEAD is the versions.yaml "verified" commit; otherwise the pin, for comparison
# Nothing is changed: no pull, no checkout. Written 2026-12-06.

set -u
HUB="$(cd "$(dirname "$0")/.." && pwd)"
FETCH=1; PI=""
while [ $# -gt 0 ]; do
  case "$1" in
    --no-fetch) FETCH=0 ;;
    --pi) PI="${2:-${UAVRT_PI:-pi@192.168.0.100}}"; [ $# -gt 1 ] && [ "${2#-}" = "$2" ] && shift ;;
    -h|--help) sed -n 2,19p "$0"; exit 0 ;;
  esac; shift
done

# components and their verified commits, from versions.yaml (two-space indent = component name)
# (no mapfile: macOS ships bash 3.2)
ROWS=$(awk '/^  [A-Za-z0-9_.-]+:$/{n=$1; sub(":","",n)} /^    verified:/{print n" "$2}' "$HUB/versions.yaml")

printf "%-26s %-22s %-24s %-14s %s\n" "component" "branch" "vs GitHub default" "local" "pin"
while read -r name pin; do
  d="$HUB/$name"
  if [ ! -d "$d/.git" ]; then printf "%-26s %s\n" "$name" "not cloned"; continue; fi
  if [ $FETCH = 1 ]; then git -C "$d" fetch --all --quiet 2>/dev/null || note=" (fetch failed)"; fi
  br=$(git -C "$d" branch --show-current); br=${br:-detached}
  def=$(git -C "$d" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || echo origin/main)
  if git -C "$d" rev-parse -q --verify "$def" >/dev/null; then
    gh="behind $(git -C "$d" rev-list --count HEAD.."$def"), ahead $(git -C "$d" rev-list --count "$def"..HEAD)"
  else gh="no $def"; fi
  dirty=$(git -C "$d" status --porcelain --untracked-files=no | wc -l | tr -d ' ')
  untr=$(git -C "$d" status --porcelain | grep -c '^??')
  head=$(git -C "$d" rev-parse --short=7 HEAD)
  case "$(git -C "$d" rev-parse HEAD)" in "$pin"*) p="=";; *) p="$pin";; esac
  printf "%-26s %-22s %-24s %-14s %s\n" "$name" "$br" "$gh${note:-}" "dirty $dirty, +$untr" "$head $p"
  unset note
done <<< "$ROWS"

if [ -n "$PI" ]; then
  echo; echo "On the Pi ($PI), ~/repos:"
  ssh -o ConnectTimeout=8 -o BatchMode=yes "$PI" 'for d in ~/repos/*/; do [ -d "$d/.git" ] || continue; printf "  %-26s %-22s %s\n" "$(basename "$d")" "$(git -C "$d" branch --show-current)" "$(git -C "$d" log -1 --format="%h %ad %s" --date=short | cut -c1-70)"; done' \
    || echo "  (ssh to $PI failed: is the Pi on the network, and does key login work?)"
fi
