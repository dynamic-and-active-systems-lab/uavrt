---
description: "Task 0-7: find out what the unpushed and untracked work in uavrt_postflight and uavrt_bearing is, and recommend keep, commit, push or discard for each item. Survey only."
model: opus
effort: high
---

Read first:
- `docs/WRITING_RULES.md`;
- `docs/TASK_COMMS.md`, including "Decisions already made" and the entries for tasks 1-1 to 1-3;
- `uavrt_postflight/CLAUDE.md`;
- `docs/SOFTWARE_CONTEXT.md` §9b before touching anything in uavrt_bearing.

## Why

Two component repositories hold work that isn't on GitHub, and Michael doesn't remember what it is.
`tools/components_status.sh` reported this on 2026-12-06:

**uavrt_postflight** (branch `main`):
- **Two commits not pushed,** both from the field-review work of task 1-2 (peaks and signal floor):
  - `e2c47a5` 2026-09-21 "Add the signal-strength floor to the field review";
  - `4844f61` 2026-09-21 "docs: document the signal floor and the phase 1 status".

  Six files changed, about 317 lines, mostly `python/test_fieldreview.py` and
  `python/validate_fieldreview.py`. The SSH remote couldn't be fetched from the planning session, so
  check that `origin/main` hasn't moved since.
- **An untracked `AGENTS.md`.**

**uavrt_bearing** (branch `main`, at `origin/main`): 18 untracked items. Most are Michael's MATLAB
working files from 2023–24:
- `DEBUGGING/` (2026-01-05);
- `bearing/`, `bearing_script.m`;
- the helpers `addNullPulsesForAngGridding.m`, `averageAtEachBearing.m`, `circmeandeg.m`,
  `circularMovMean.m`, `extractMaxAtEachBearing.m`, `movAvgSig.m`, `sumPulseGroups.m`,
  `doapcaTEMPSINCEOFFLINE.m`;
- `main_example.cpp`;
- several CSVs (`bearing_example.csv`, `bearings.csv`, `rotation_example*.csv`, including one named
  `rotation_example copy.csv`).

The repo also has local branches `backup-master` and `pulse_tables`.

uavrt_localize has one stray untracked `bearing_example.csv`; include it.

## What to do

1. **uavrt_postflight:**
   - Fetch. Read both commits, and check whether their content is already on `origin/main` (another
     route, a later commit, a merged pull request) or still only local.
   - Run the Python tests that the commits touch.
   - Read `AGENTS.md`: is it a duplicate of `CLAUDE.md`'s pointer, like the hub's, or something
     else?
   - Recommend push, rebase-then-push, or drop, with the reason.
2. **uavrt_bearing**, for each untracked item:
   - what it is, in one line;
   - whether anything tracked calls it or duplicates it. Compare with the tracked code, the
     submodule `uavrt_localization_utils`, the `pulse_tables` and `backup-master` branches, and
     uavrt_postflight;
   - whether it looks like work in progress worth keeping.

   Then recommend, per item: commit (and where), keep locally but ignore, or move to an archive
   folder outside the repo. Do the same for the two local branches: are their commits on any remote?
3. **Change nothing.** Write the findings and recommendations in a `docs/TASK_COMMS.md` entry, as a
   table per repo, and stop for Michael's decisions. Only after he answers: carry out what he chose,
   commit in the component repo, and hand the pushes to him.
