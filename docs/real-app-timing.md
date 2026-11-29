# Timing the real app solver

The recovery probes (`examples/*/recovery-probe.mjs`) time our own GAC + DFS
mock. That mock measures deduction strength — candidates recovered, search nodes
cut. It does not measure what SudokuMaker does. The app has its own solver, and a
custom component's `update` runs inside it. A deduction that cuts nodes in the
mock can still cost more than it saves in the app.

`examples/_shared/app-solve.mjs` times the real solver. Use it to settle "does
this deduction pay for itself?" (CODING_STANDARDS.md) on the engine that ships.

## Protocol

- **Trigger.** Time a change whenever a deduction is added to or removed from a
  component's `update`.
- **Tool.** Run `just time <example>` (add `--ring-clues` for an example whose
  clues live in the ring: numbered-rooms, skyscraper).
- **Quiet machine.** Non-deterministic solve off, and no other solver or gate
  running: the driver warns when the one-minute load average is above half the
  core count, and a row taken under that warning is not a measurement (§
  Caveats, "Time on a quiet machine").
- **Two rows per fixture.** Every fixture is timed twice: **cold**, from the
  stripped board, and **after-logical**, from the state a player reaches once
  the app's own logical solver has run. A deduction can pay off from an empty
  board and be worthless once the app's logic pass has already made those
  cuts, or the other way round. `just time` prints both rows.
- **Bar (the two-row ship rule).** A change ships when it clears **≤ 0.9×** on
  one of the two rows and stays **≤ 1.1×** on the other, each median measured
  over 3 reps with non-deterministic solve off. A row where **both** sides
  read 0 ms places no constraint — the logic pass finished the board, so
  nothing was timed — and the other row decides. A 0 ms baseline the candidate
  does *not* match is the opposite: the board used to need no search and now
  does, which sinks the change. `just time` prints the
  `two-row rule: SHIP` / `NO SHIP` line; each row's own `PASS`/`FAIL` is that
  row's 0.9× result alone, not the gate.
- **Bar for a gate change.** A change that adds or moves a gate in front of
  an existing rule and adds no deduction cannot reach 0.9× — on the shipped
  board every line is a house, so the rule runs as before. Such a change ships
  at **≤ 1.1× on both rows**, 3 reps, non-deterministic solve off; "unchanged"
  is the pass (#197). The same bar covers any change that adds no deduction and
  so cannot reach 0.9× — dropping a memo, say, which strictly adds work (#329).
- **Local fixture.** Each example's local link (`PUZZLE_LINK_local.txt`) gets
  one local row in the README: `just time <example> --board
  PUZZLE_LINK_local.txt` (#197). On most examples that board is bent paths
  (`build_size.py --paths`), the board for timing a rule that runs on a bare
  line; on outside-sudoku, whose rule needs a straight line, it is the frame
  lines drawn as groups (`build_size.py --local`, #268).
- **Record.** Paste both printed rows into the example's README, under a
  `## Timing` section.
- **Link vs link, when no component changed.** A change to the *board* --
  regenerated links, a different constraint shape -- leaves `just time` with
  no candidate to build, so it prints baseline-only rows and no ratio. Time
  the committed link before the change against the committed link after it
  with `just time-link <before> <after>`, and say in the README that the row is
  that comparison rather than a `just time` row.
- **Any link: `just time-link`.** `just time-link <link_file>` times one link at
  any path, inside the repo or not, and prints the cold and after-logical rows
  (3 reps each, non-deterministic solve off). `just time-link <a> <b>`
  interleaves one rep per link per round, the lead alternating, and prints
  both medians and the b/a ratio on each row. The link is timed as given:
  nothing is stripped (`searchable_link.py` does that), so a link with entered
  ring clues needs `--ring-clues`. The verdict cell is `—`: no candidate
  component is involved, so the two-row rule does not apply. A link whose
  every rep times out ends in the same refusal as `just time`. It drives
  sudokumaker.app only; SudokuPad links are not timed.
- **Interleave a comparison, one rep per variant per round.** Never run each
  variant as a block. Under machine load the blocks drifted far enough to
  reverse their own ordering twice, and the same pair read 1.00x/1.22x one way
  and 1.00x/0.73x the other (#394).
  The cost: a link whose every rep times out raises only after the last
  round, so a cold baseline DNF spends up to 3 candidate reps first (#683).

The rest of this doc is the mechanics behind that command: how the driver
reads the app's readout, how to strip a link so the solver searches, and how
the offline recording works.

`just time <example>` runs the whole loop below in one command: it builds a
candidate link in-process (`link_swap.swap_build`, the call every
`build_link.py --component` ends in), the committed link with the
working-tree component and backend swapped in, times baseline and candidate 3 reps each in both modes (one rep per variant per round, the lead alternating), and prints one
paste-ready row per mode (date, app version and logical-steps setting, board,
both medians, ratio, and that row's PASS/FAIL at candidate <= 0.9x baseline;
the second cell reads `v2026.10.05-abc, logic steps: none`) followed by the
`two-row rule:` line. Byte-equal candidate code prints baseline-only rows.

Two modules own that loop. `examples/_shared/app_timing.py` is the driver:
`app_solve` runs `app-solve.mjs`, `run_app_solve` and `combine_reps` interleave
and aggregate the reps, and `time_modes` (both modes, one place), `build_row`, `build_link_row` and `ship_verdict`
pin the row format and the two-row rule; `just time-link` and `count_calls.py`
import it directly. `examples/_shared/time_example.py` resolves the candidate
(component file, backend file, the swapped link) and calls the driver. Their
offline tests are `app_timing.test.py` and `time_example.test.py`.

The baseline is the link file on disk, and the paste target that built it is
identified at git HEAD, else at the merge base with `origin/HEAD` (or
`origin/main` in a clone that has no `origin/HEAD`). So a
backend edit (`main.js`, `main-global.js`, a `_shared/` backend) is timed
whether it is uncommitted or committed on the branch (#1033): the file that
matches the link at either commit is the baseline, and its working-tree copy
is swapped into the candidate. **Time before you regenerate**: a `PUZZLE_LINK*.txt`
rebuilt against edited code is not a baseline — the link the candidate would be
judged against no longer exists in the tree — and `just time` refuses rather
than time the change against itself. Commit the regenerated link, or time first
and rebuild after.
`--board <file>` times a different committed link in the example dir instead
of `PUZZLE_LINK.txt` (`link_swap.swap_build` swaps the candidate into it),
and the row's board column then names the file. The
manual steps below are what it automates.

An example that registers more than one component (hit-counts and
running-start each register a `Pair` component alongside the main one)
declares which one `just time` follows: its `example.toml` sets
`timed_component = "<ComponentName>"`, which every example's manifest carries.
The driver fails loud — `ValueError` for a name the board does not register,
`FileNotFoundError` for a name with no `.js` file in the example directory or in
`_shared/` — rather than guess which edit to time.

`--component <ComponentName>` overrides that declaration for one run. An
example whose boards register different components has no single right answer
to declare: skyscraper's global board runs the two-clue DP and its local
boards run the one-sided DP, so timing a local board names it —
`just time skyscraper --ring-clues --board PUZZLE_LINK_6x6_local.txt
--component SkyscraperOneSidedComponent`. The name is checked against the
board's registered components and its working-tree file, and fails the same
loud way.

## How it works

`app-solve.mjs` loads the link, clicks the "Find all solutions and valid
candidates" button (the `ShowCandidates` icon), and reads the time the app
prints. That button searches the whole tree to prove uniqueness, so it runs the
custom component's `update` on every node — the work we want to time. Reading
the app's own readout, not a self-computed clock, keeps it honest.

With `--after-logical` the driver first clicks the app's own logical solver
(the `AutoStep` icon) and waits until the "Stop solving" button has been gone for three samples, then clicks the
same button and reads the same readout. The printed row has the shape of the
cold row; the header line names the mode.

The app prints **two** readouts, one per phase: "✨ Solved — took 2.3s" when it
finds the first solution, then "This is a unique solution. took 0.4s" when the
second search finishes. The driver waits for the verdict text, then reports
the first-solve time, the uniqueness-search time, and their sum, per rep,
plus a median line for each of the three. An earlier version returned at the
first "took" it saw; on a slow board that timed the first phase only and
reported nonsense (500 ms for a 19 s search).
A rep with verdict `?` means the verdict never appeared: it reports `null`
for all three times and is excluded from the medians.

**A refuted board (verdict `impossible`).** A board with no solution ends in one
of two readouts, neither with a "took": `This puzzle is broken: <the
component's puzzle.stop message>` (a component refuted it in `initialize`,
tens of ms after the click) and `Puzzle is impossible` (the first search branch
refuted it). The driver reads both as verdict `impossible`, prints
`refuted, no time  [impossible]` for the rep, and counts it in `repsRefuted`,
not `repsTimedOut`. ADR 0001 makes the app's readout the only clock, so there
is no time to record: a row cell for a refuted link reads `refuted (no time)`,
never a wall-clock figure, and its ratio cell is `—`.
Within one run, the two-row rule reads a refuted side by what the other side did.
Both refuted is `NO TIME` (no constraint, the other row decides). One side
refuted and the other timed is `FAIL` (infinite ratio, `NO SHIP`): a board the
baseline solved has a solution, so a candidate that refutes it dropped that
solution, and a baseline that refuted what the candidate now solves changed the
board's answer. A link whose every rep refuted is a refuted link; reps that
disagree (some refuted, some timed or timed out) end the run with a
`reps disagree` error naming the counts. A baseline that times out on every
rep still ends `just time` before the candidate's rows print (the DNF refusal).
A DNF → refuted pair therefore arises across recorded rows, not inside one run:
an earlier row recorded the board as a DNF, and a later row records it as
refuted. Read that pair as a **pass on that row**: a refutation the app reaches
is a finished solve, where a DNF is not.

Before each run the driver turns **off** "Non-deterministic solve" (Solver
settings → Solutions finder → Advanced settings). With it on, the same board
swings 10×–20× run to run and the numbers are noise; off, the solver walks a
fixed order and the timing is repeatable. The step fails loud if the toggle is
missing, so a run never silently times a non-deterministic solve.

In the same panel the driver pins "Logical steps to try before
brute-forcing" to **empty**, the app default and what a player gets: naked
and hidden singles only, every heavier technique off (#1026; Chris ruled
empty, not all types, so rows stay comparable with every earlier timing).
That list decides whether a hard board finishes at all: Olive Garden
branched 222 202 times in 293 s with it empty and finished in 7.6 s with
every type on (`docs/research/2026-11-29-app-search-vs-autostep/`). The
driver clears any step that is on, reads the list back, and prints the
setting on every row's version cell (`logic steps: none`) and on
`app-solve.mjs`'s header line. It fails loud when the list cannot be found or
a step stays on. Rows recorded before #1026 carry no such cell; they ran with
the app default, which is empty in the recorded app v2026.10.05.
Everything else stays at the app default.

The link must make the solver **search**. A finished link stores the whole
solution in its cells, so the solver only verifies a filled grid — fast, and
equally fast for every code variant. **Strip the link first, every time.**
`searchable_link.py strip` keeps only given cells and drops every value and pencil
mark; `searchable_link.py empty` keeps the outer ring too, for puzzles whose clues
sit there as non-given values (Numbered Rooms, Skyscraper). Pick the mode by
where the clues live, never by habit: `empty` on ISOFILL left 36 solution
values in the ring and produced a false "unique in 2 s". The app tells you when
you got it wrong — its verdict reads "based on already entered values and pencil
marks". A number read off such a run is not a timing — and the tools refuse
it: `app-solve.mjs` counts the blue (entered) digits on the loaded board and
exits with an error unless you pass `--ring-clues`; `searchable_link.py` refuses to
write a link that is not stripped; `time_example.py` strips by default.

To compare two code variants you need one board solved by each. Both examples
ship a same-board pair: `PUZZLE_LINK.txt` (ours) and `PUZZLE_LINK_original.txt`
(the original wrapper code on the identical board), built by each example's
`build_original.py`. Empty each and time them.

To count how often the app calls a component's `update` on one run:
`uv run examples/_shared/count_calls.py skyscraper
examples/skyscraper/SkyscraperPairComponent.js --ring-clues`. It makes a probe
copy of the component that `console.log('[probe] calls=...')` every 500
calls, swaps it into the example's link in-process (`link_swap.swap_build`),
and runs `app-solve.mjs` on the emptied link; the driver relays every browser console
line that starts with `[probe]` and drops the rest. To count anything else
(how often a branch fires), patch the probe copy by hand the same way. Worked
example: `docs/research/133-skip-unchanged.md`.

## Offline runs: the recorded app

Both drivers serve the app from `examples/_shared/sudokumaker.har` through
Playwright's `routeFromHAR`, so a run never touches the network. The file is
**checked in** (3.7 MB, 30 requests, one host), which is what makes a timing
reproducible: every machine and every rerun measures the same app build. The
puzzle rides in the `?puzzle=` query; on replay that document request is
rewritten to `/` (the same app index), so one recording covers every puzzle.

Re-record after a SudokuMaker release, and only then — the recording pins the
version every recorded timing was measured against:

```sh
SM_LIVE=1 node examples/_shared/app-solve.mjs <link> 1   # loads live, rewrites the HAR
```

Check the version the readout prints, and say in the commit which build the
new recording holds. `SM_OFFLINE=1` cuts the browser's network, which proves
a replay is complete rather than quietly falling through to the live site.
With no HAR on disk (a fresh clone that skipped it), the first run records one
itself.

## app-strip.mjs: unattended greedy clue removal

`examples/_shared/app-strip.mjs` uses the same app, and the same solve
button, as a uniqueness oracle for greedy clue removal — finding how few
givens a puzzle can ship with. Unlike a driver that rebuilds a link and
launches a fresh browser per trial (several seconds of reload overhead every
removal), it loads the puzzle link **once** and drives the app's own puzzle
editor directly for every trial after that:

```sh
node examples/_shared/app-strip.mjs <link_file> <out.json> [seed] --grid <puzzle.json>
```

`--grid` rows may be integer arrays or digit strings (isofill's `gen.json`
shape); the output keeps the shape it was given.

For each given cell, in a seeded-random order: click the cell, press Delete,
click `ShowCandidates`, and read the verdict. `unique` keeps the cell
removed; anything else (not-unique, a timeout, or a `?` that still has no
verdict after one retry) restores the digit — as a GIVEN, by clicking the
cell again and pressing the digit key, never as an entered (played) value.
Between trials it clicks "Stop solving" (the verdict search keeps running in
the background after the first readout) and then SelectAll + ClearAll, which
wipes stray candidate marks without touching any given — both a no-op when
there's nothing to clear. Left unclean, those marks silently redirect the
next digit keystroke from "set given" to "toggle candidate mark," so the
driver throws rather than continue on a board it can't confirm is clean; it
also throws if a verdict comes back "based on already entered values and
pencil marks" — that's not a real uniqueness proof, and passing it through
would drop clues the puzzle needs. The output JSON
(`{"grid": [...], "clues": [[r,c], ...]}`) is written after every successful
removal, and a `timeout` rung's clue set is also written to
`<out>.timeout-<n>.json` — a candidate hard grid, worth a CP-SAT check.

Verified against `examples/isofill/PUZZLE_LINK.txt` (35 givens, every single
removal known non-unique by construction): `minimum 35 givens` on three
separate seeded runs (seeds 1, 3, 7), roughly 8 s per trial end to end. A
100-given board (the `gen_32g.json` grid with every cell given) confirms the other direction — early
removals come back `unique` at 0 ms, straight off the app's own readout.

**A digit above 9 needs the on-screen pad, not the keyboard** — SudokuMaker
has no hotkey past 9 (#293). `app-dom.mjs`'s `openWidePad`/`enterDigit`
(called by `restoreGiven` for every digit) open the pad and click through it
instead. The pad has two screens (1-9, then 10-12 behind its "..." pager,
`Icon VerticalDots`), and once the pad is open, keyboard hotkeys 1-9 stop
working while the second screen shows — pressing "2" then does nothing at
all, found live with a fillomino 9x9-digits-1-12 board (#307) and fixed by
paging back before every keypress, not just every click. Verified against a
9x9 cap-12 sampled grid stripped from 81 to 27 givens with no restore
failures, mixing digits 1-9 and 10-12 throughout the run.

## Reproduce

Install the browser once, build the searchable links, then run:

```sh
npm i && npx playwright install chromium

# Numbered rooms: blank-clue board (8 arrows, one interior given), ours vs
# original code. Already searchable, so no emptying needed.
node examples/_shared/app-solve.mjs examples/numbered-rooms/PUZZLE_LINK.txt 3
node examples/_shared/app-solve.mjs examples/numbered-rooms/PUZZLE_LINK_original.txt 3

# Skyscraper: the shipped same-board pairs, emptied first so the solver searches.
uv run examples/_shared/searchable_link.py empty \
  examples/skyscraper/PUZZLE_LINK.txt /tmp/sky_ours.txt
uv run examples/_shared/searchable_link.py empty \
  examples/skyscraper/PUZZLE_LINK_original.txt /tmp/sky_orig.txt
node examples/_shared/app-solve.mjs /tmp/sky_ours.txt 3 --ring-clues
node examples/_shared/app-solve.mjs /tmp/sky_orig.txt 3 --ring-clues

# ISOFILL: no ring clues, so STRIP (givens only), never `empty`. "Original" is
# the count-floor-only component before #79; take its link from history.
git show c5569cd~1:examples/isofill/PUZZLE_LINK.txt > /tmp/iso_orig_full.txt
uv run examples/_shared/searchable_link.py strip \
  examples/isofill/PUZZLE_LINK.txt /tmp/iso_strip.txt
uv run examples/_shared/searchable_link.py strip \
  /tmp/iso_orig_full.txt /tmp/iso_orig_strip.txt
node examples/_shared/app-solve.mjs /tmp/iso_strip.txt 3
node examples/_shared/app-solve.mjs /tmp/iso_orig_strip.txt 3

# The after-logical row for the same board: the app's logic pass first, then
# the timed search.
node examples/_shared/app-solve.mjs /tmp/iso_strip.txt 3 ShowCandidates --after-logical
```

Past results live with the change that produced them: each example README's
`## Timing` section, `docs/research/`, and the commit history. This doc states
the method, not a running log.

## Caveats

- **Numbers are machine- and run-specific.** Read the ratios and orders of
  magnitude, not the absolute milliseconds.
- **Turn non-deterministic solve off.** `app-solve.mjs` does this before every
  run; it is what makes the reps agree (the medians above vary by <5% run to
  run). With it on, the same board swings 10×–20× and the numbers are noise.
- **Time on a quiet machine.** Another solver, a build or a test gate on the
  same box makes the same board read 2× slower: #384's identical link, component
  and driver read 12.2 s and 23.6 s at a one-minute load average of 27.7 on 32
  cores, and both readings were voided. `app-solve.mjs` reads the load average
  before and after every rep, prints both on the rep row (`load 1.25->3.50`) and
  in the JSON line (`loads`, `loadThreshold`, `busy`), and prints a `WARNING`
  on stderr when either reading is above **half the core count**. `just time`
  forwards that warning and marks the pasted row's verdict cell
  (`PASS (BUSY load 27.7 > 16)`), so the row says so after the terminal is
  gone. Pass `--refuse-busy` to `app-solve.mjs` to exit 2
  at the first busy reading instead, which voids the run. A row taken under a warning is not a
  measurement: re-run it once the load is down, and never ship a ratio or the
  #326 absolute ceiling from one. Check with `uptime` before a run.
- **Match the technique set.** The Solutions finder defaults to "singles only".
  Turning on the heavier techniques (X-Wings, by contradiction, …) makes a weak
  component crawl for minutes on the same board. `app-solve.mjs` pins the
  list to empty and names it on each row; compare like with like.
- **The icon name can drift.** The solver controls are unlabeled icons;
  `app-solve.mjs` addresses them by their `<svg class="Icon NAME">`
  (`ShowCandidates`). SudokuMaker is pre-release — if an icon name changes,
  re-probe.
- **This replays the recorded app (the HAR replay of sudokumaker.app; `SM_LIVE=1` re-records it).** It is not part of `just check`.
- **Never time with entered values present.** The app solves from the cells as
  loaded, givens and entered values alike, and says so: "This is a unique
  solution (based on already entered values and pencil marks)". Strip first.
  `app-solve.mjs` enforces it: any entered (blue) digit on the board, or that
  phrase in the verdict, is an error unless `--ring-clues` is passed.
  **The one exception:** marks the app's own logical solver made inside the
  same driver run, under `--after-logical`. The driver still checks the board
  it *loaded* is stripped, before the logic pass runs, so the only marks the
  timed search can meet are the ones that pass put there.
  `app-solve.mjs` reports `[timeout]` when the app stops at its own limit and
  `[not-unique]` on "Found N solutions"; both carry null times, because neither
  readout holds a "took". A not-unique run is not always timeless: the other
  readout the app writes for it, "Solved took 100ms / This puzzle has multiple
  solutions. took 50ms", carries both times and parses to a real sum
  (`app-solve-lib.test.mjs`, "a not-unique verdict still reports both times").
  That is why `docs/frame-link-verdicts.md` records not-unique rows with times
  on them. The verdict does not decide whether there is a time; the readout does.
- **Pick the strip mode by where the clues live.** `strip` keeps givens only.
  `empty` also keeps the outer ring, because a clue is not always a given:
  Numbered Rooms stores its outside clues as non-given cell values in the ring,
  and stripping them makes the app report "not unique" (verified). Use `empty`
  for the edge-clue examples and `strip` for everything else (ISOFILL).
