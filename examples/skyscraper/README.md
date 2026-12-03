# Skyscrapers, interactive outside clues — a worked custom constraint

Each outside cell holds a digit. That digit is the number of buildings visible
along its line. A building is visible when it is taller than every building
before it, read inward from the clue. The clue cell is part of the puzzle: many
clues start blank, and the solver reads them off the line. That is what
"interactive" means here.

For example, a line reading `238145679` inward from its clue gives a clue of
**4** — you see 2, 3, 8, 9. Read the other way, `976541832` gives **1**, the 9
alone. The 4x4 and 6x6 puzzles carry the same rule at their size.

## Why replace the built-in

SudokuMaker ships `SkyscraperComponent`, and the built-in "Skyscraper Lines"
template wraps it: a small component watches the clue cell and, once that cell
holds a value, calls `replaceComponent(instance, new SkyscraperComponent(...))`.
Two things follow, and both hurt an interactive clue:

- **It does nothing while the clue is blank.** It removes no candidate from the
  clue and none from the line. So it never helps the solver deduce a blank clue
  — the whole point of an interactive outside clue.
- **It never couples the two ends of a line.** Each clue is on its own.

So this example is one self-contained component per line that reads both end
clues and the whole line together. It follows the same
shape as `../running-start/`; see `../../docs/gotchas.md` on why a custom
component must not lean on `replaceComponent`.

## Two variants, one component set

The example ships two links from the same files (`../../docs/line-contract.md`):

- **local** (`main.js`, `PUZZLE_LINK_6x6_local.txt` and
  `PUZZLE_LINK_local.txt`) — the author draws the groups.
  A group is one clue and one line of any shape, clued at one end only, and it
  gets a `SkyscraperOneSidedComponent`: the one-sided DP, sound on a line
  whose digits repeat.
- **global** (`main-global.js`, `PUZZLE_LINK.txt`) — no groups. The backend
  reads all 4n frame lines off the board through the shared reader it splices
  in (`examples/_shared/frame-lines.js`, `docs/example-layout.md`), and
  registers the two-clue DP per line and nothing else. The DP is a decision
  procedure for a whole line, so it subsumes the one-sided DP and global does
  not run one beside it.

The two-clue DP checks nothing on a line that is not 1 to its own length, so a
frame that is not square, or that has more digits than a line has cells, takes
`main-global-one-sided.js` instead: the same frame lines, one one-sided DP per
clue. Its chosen lane there is `main-chosen-one-sided.js`. No link here ships
either; the combiner (`tools/combiner/`) does.

Each link ships what its own backend registers, and nothing else: a global
link carries the two-clue DP, a local link the one-sided DP. `build_size.py` names the two sets as `COMPONENTS` and
`LOCAL_COMPONENTS`, and each lane's `check` (`lanes.Lane.check`) asserts both that the link matches
its lane and that no backend registers a component the link left out.

## What the components deduce

**`SkyscraperPairComponent.js` — one per line, both clues at once.** A line is
a full house, so its tallest building is exactly `n`, at one cell: the peak.
The left clue is `1 +` the left-to-right maxima before the peak; the right clue
is `1 +` the right-to-left maxima after it. The prefix and the suffix are
disjoint and together use every digit below `n` exactly once, so each is a DP
over *subsets* of those digits — the state is the subset used so far plus the
count of buildings seen — and the two DPs join at every cell that can still
hold the peak, pairing a subset on one side with its complement on the other.
A subset fixes both how many cells are filled (its popcount) and the tallest so
far (its highest digit), so a whole DP layer is one bitmask of counts per
subset, held in one reused buffer indexed by subset.

The permutation is the whole premise, so `update` and `validate` both ask for
it at solve time: the line must be a house whose live candidates union to
exactly `{1..length}`. That one gate carries everything the DP assumes — the
peak digit is the line's length, no cell holds 0, and no digit appears twice —
and the component asks the app for it rather than reading it off `minDigit` or
off the line's length. It re-asks until the gate opens, so a board that keeps a
0 on the line until a cage takes it away is not locked out for good.

- **Clues from the line:** a clue value is feasible only when some peak position
  realizes it on its side while the other side realizes some value the other
  clue still allows. The component removes every clue value no peak position
  supports.
- **Line from the clues:** each cell keeps `n` only where the peak can sit, and
  keeps a smaller digit only when it lies on some prefix or suffix path that
  finishes with both clues accepted. This is arc consistency for the pair of
  clues, not a min/max bound, and it subsumes the `L + R <= n + 1` cap.

Tracking the digit subset makes the sweep exact for a line: a value survives
only when some full line assignment consistent with the candidates and both
clues uses it. The true line is a permutation, so every one of its steps is a
transition the DP takes and no true value is ever removed.

**`SkyscraperOneSidedComponent.js` — one per drawn group, one clue.** The
local line component, and the only rule that runs on a line an author drew. A DP
over `(position, tallest so far, visible count)`. What a cell may hold depends
on the prefix through nothing but those two numbers, so with the position they
are the whole state. A forward sweep finds the states a prefix can reach; a
backward sweep, seeded at the far end with the clue's own candidates, finds the
states a completion can still finish from; a digit stays where the two meet.
One 32-bit mask of visible counts per `(position, tallest)` is a whole layer,
and the clue keeps exactly the counts the finished line can reach.

The state is exact for a line whose cells are tied to nothing but their own
candidates, which is every line an author draws, so the sweep is a **decision
procedure**: a value survives only when some fill consistent with the candidates
and the clue uses it. The true line is one of those fills, so no true value is
ever removed. None of that needs a house, a full house, or digits starting at 1,
so it runs on every line kind with no gate.

`const ALLOW_TIES = false` at the top of the file decides what a tie means: with
`false` a building level with the tallest so far is hidden, with `true` it
counts as visible. Flip the constant in the pasted segment, and say the same
thing in the puzzle's rules text.

### The per-side count, removed (#404)

An earlier version registered one more component per side of the frame:
`SkyscraperSideComponent`, stating that exactly one of a side's n clues is a
`1`. The rule is true — a clue of `1` says its building tops its whole line,
the lines' first cells are a house, and the tallest of them stands on exactly
one line — but it is *implied* by the line rule the two-clue DP already
decides, and on a frame every line is a full house, so the DP is always at
full strength and gets there first.

It was measured three ways and earned nothing in any of them. It is gone;
the numbers are under `## Timing` below.

## Is it faster than the original?

Yes, by a wide margin — the original does not solve an interactive puzzle at all
within a sane search budget. `recovery-probe.mjs` runs both wirings over the same
generated puzzle, on top of a Régin-strength all-different floor, and counts the
search nodes a uniqueness solve takes. Fewer nodes means the constraint pruned
more and the solver guessed less.

| puzzle | ours | original |
| --- | --- | --- |
| `gen_4x4` | 0 nodes | did not finish (200k-node cap) |
| `gen_6x6` | 8 nodes | did not finish (200k-node cap) |
| `gen_9x9` (shipped board, seed 610) | 45,731 nodes (~2 min; golden capped at 5k) | not run |

In the real app the shipped `PUZZLE_LINK.txt` is proved unique in **7.4 s**
(`just time skyscraper --ring-clues`). It is the hardest unique board a
560-seed scan found (#140, #161), so it doubles as the timing board. The
first shipped board handed the solver 58% of its ring and read 0.3 s; before
the pair component it ran past the app's 300 s limit. Node counts and app time are different measurements — reps,
dates, and app version in `../../docs/real-app-timing.md`.

The reason is the interactive clue. The puzzle's one solution needs the skyscraper
deductions; the sudoku rule and the shown clues alone do not pin it. Ours deduces
the blank clues and prunes the lines, so it solves by nearly pure logic. The
original deduces nothing about a blank clue, so it must *guess* every blank clue,
and it wanders. The probe models the original's built-in as a one-clue forward
prune, gated to fire only once a clue is pinned — so the original gets every
per-line deduction for a known clue. The gap is exactly the features it lacks:
blank-clue deduction and two-clue coupling. Run it:

```
node examples/skyscraper/recovery-probe.mjs gen_6x6.json            # root recovery + soundness
node examples/skyscraper/recovery-probe.mjs gen_6x6.json --search   # solve, count nodes
```

## Files

- `main.js` — the local backend segment: one `SkyscraperOneSidedComponent`
  per drawn group. A group of one cell is a clue an author has started and not finished,
  so it is skipped.
- `main-global.js` — the global backend segment: reads all 4n frame lines off
  the board through the shared reader it splices in (`examples/_shared/frame-lines.js`,
  `docs/example-layout.md`), then registers the two-clue DP per line.
- `SkyscraperPairComponent.js` — the two-clue DP: both clues, the whole
  line, and the final check. Global and chosen lanes only.
- `SkyscraperOneSidedComponent.js` — the one-sided DP: one clue, one drawn
  line of any shape. Local and chosen lanes only.
- `main-chosen.js` — the chosen lane: only the ring cells in its one drawn
  group are clues (`docs/line-contract.md`, "The chosen lane").
- `main-chosen-one-sided.js` — the chosen lane for a frame whose lines are not
  all 1 to their own length: the one-sided DP for every chosen clue.
- `soundness-harness.mjs` — Node soundness fuzz for the pair component.
  Soundness = the component never removes a cell's true value. Run it:
  `node examples/skyscraper/soundness-harness.mjs` (`FUZZ=20000` for the deep
  run).
- `recovery-probe.mjs` — runs both wirings (ours and the original) over a built
  puzzle to compare solve work. Root recovery and soundness by default,
  search-node counts with `--search`. See "Is it faster than the original?".
- `build_size.py` — builds the whole document for any grid size: a grid, the
  derived clues, a minimal set of interior givens and shown clues carved to a
  unique solution (OR-Tools), and the encoded link. Blank clues are the
  interactive ones. It shares `main-global.js` and the component files, so a
  fix there flows to every size on the next run:
  `uv run examples/skyscraper/build_size.py 4 2 2`
  `uv run examples/skyscraper/build_size.py 6 2 3`
  `uv run examples/skyscraper/build_size.py 9 3 3`
  The three args are the grid size, the box height, and the box width
  (`box_height * box_width == size`). An optional fourth arg caps the seed count.
  `--paths` builds the local board instead: bent paths in place of the straight
  frame lines, shipped as drawn groups on the `main.js` lane, so the one-sided
  DP has a board to play and to time:
  `uv run examples/skyscraper/build_size.py 9 3 3 3 --paths`
- `build_size.py --rebuild <n>` — re-encodes a committed board from its
  `gen_*.json` with the current component and backend code, no fresh search, so
  a shipped link never carries a stale snapshot:
  `uv run examples/skyscraper/build_size.py --rebuild 9`
  (`--paths` for the local board).
- `PUZZLE_LINK_local.txt` / `gen_local.json` — the 9x9 local board: 36 bent
  paths, 35 of them repeating a digit, drawn as groups. It is carved to CP-SAT
  minimality (6 interior givens), which puts it past what SudokuMaker's own
  search closes — a stress board, proven unique by OR-Tools, not a board to sit
  down with. `PUZZLE_LINK_6x6_local.txt` / `gen_6x6_local.json` are the 6x6
  twin: the local board the app finishes, so it is the one to play and the one
  that carries the local timing row.
- `PUZZLE_LINK_10x10.txt` / `gen_10x10.json` — the 10x10 (2x5 boxes) board that timed the lifted cap.
- `PUZZLE_LINK_4x4.txt`, `PUZZLE_LINK_6x6.txt`, `PUZZLE_LINK.txt` (the 9x9) —
  built links. Open one to play the example.
- `gen_<n>x<n>.json` — the grid, clues, shown clues, and givens for each built size.
- `original/` and `build_original.py` — ChinStrap's original wrapper code, plus
  a re-encoder that rebuilds the same generated puzzle with it. `PUZZLE_LINK_original.txt`
  (9x9) and `PUZZLE_LINK_4x4_original.txt`/`PUZZLE_LINK_6x6_original.txt` are the
  same grid, givens, and clues as the improved links, so you can compare the two
  solve experiences directly:
  `uv run examples/skyscraper/build_original.py 9`
- `verify.py` (+ test) — proves a shipped global board still matches its
  `gen_<n>x<n>.json`, that the solution recorded there really solves it, and
  that it still has exactly one solution, under the CP-SAT model
  `build_size.py` carved it with. One solve per board, and it finds the boards
  by their gen files, so `just check` sweeps all of them; by hand, `just
  verify-skyscraper [size]`.
- `build_link.py` — rebuilds a committed board link with one named
  component's code swapped for a candidate file, board and clues unchanged:
  `uv run examples/skyscraper/build_link.py --component SkyscraperPairComponent.js --out /tmp/candidate.txt`.
  Defaults to `PUZZLE_LINK.txt`; `--board <file>` swaps against another
  committed link instead. See `docs/real-app-timing.md`.

## Share checklist, walked

`docs/share-checklist.md`, criterion by criterion, against `PUZZLE_LINK.txt` —
the 9x9 global board, seed 610 — as it ships. This is the record the checklist
asks for; re-walk it whenever the board or the rules text changes.

**Free gate** — `just check-full` green: lint, probe goldens, every example's own
tests, the soundness fuzz at zero violations, the never-weaker floor, and
`check_layout.py` over every committed link in this example.

The three mechanical criteria, checked by `check_layout.py`:

- **Opens clean** ✓ — 27 filled cells, every one of them a given; every other
  cell is `{}`. Nothing is stored as an entered value. The four corners are
  among the empty ones: `frame-corners.js` pins them, so no digit is drawn
  there for a recipient to read.
- **Ring not filled end to end** ✓ — 20 of 40 ring cells hold something, all of
  them shown clues. The 16 clues left blank are the interactive ones, which is
  the point of the board, and the 4 corners carry nothing.
- **Rules prefix** ✓ — "Normal sudoku rules apply on the inner grid."

1. **Uniqueness proven on the shipped board** ✓ — CP-SAT (`carve.unique`,
   the same model `build_size.py` carves against) run on the exact `gen.json`
   behind this link: unique, 0.5 s, 2026-09-08. The link decodes back to that
   board — the 7 interior givens and the 20 shown clue values match `gen.json`
   cell for cell. The real app agrees independently, proving it unique in 7.4 s
   (`just time skyscraper --ring-clues`, above). The board cannot outlive that
   proof: `verify.py` re-runs it on every `just check`, for every global board
   the example ships, along with the two checks that make it a proof about
   *this* board —
   the committed link still decodes to what `gen.json` records, and the
   solution it records really solves it. `just verify-skyscraper [size]` is the
   same check by hand. Every other link that runs the shared frame backends is
   swept in the app the same way, and the verdicts are recorded in
   `../../docs/frame-link-verdicts.md`.
2. **Rules text stands alone** ✓ — "Normal sudoku rules apply on the inner
   grid. Skyscrapers (interactive outside clues): each outside cell holds a
   digit equal to the number of buildings visible along its line. A building is
   visible when it is taller than every building before it. Blank outside cells
   are interactive: read them off the line as you solve." A worked example
   follows, both directions. No repo jargon, no component names, and nothing
   the recipient has to do to the board before playing it: the rules text is
   one paragraph and describes only the puzzle.
3. **Clue set curated** ✓, read against the carve the way the criterion says.
   `build_size.py` carves both the interior givens and the shown clues by
   greedy drop-one under CP-SAT, and the result is minimal — re-verified
   2026-09-08 by removing each of the 7 givens and each of the 20 shown clues
   in turn and re-proving (27 solves, 6.3 s): every single removal costs
   uniqueness, so no clue on this board is unnecessary.
4. **Component reads well at its source** ✓ — the link carries the one global
   component, and its file in this repo carries the commentary.
   `SkyscraperPairComponent.js` opens with a 35-line `//!` overview (the rule,
   the peak split, the subset DP and its state, why soundness holds, and the
   permutation precondition both entry points re-check) and carries a short
   `//!` note per step of the sweep — 58 `//!` lines in all.
   **None of it ships** (#385): `minify.py` strips every comment from the copy
   baked into the link, so a recipient opening this board reads the algorithm
   and nothing about it. Skyscraper has no annotated twin (`../../docs/share-checklist.md` § 4
   says what that leaves a recipient). The criterion is checked against the
   file in the tree, not against the blob.

## Paste into SudokuMaker

To draw your own lines, add a custom local constraint and paste `main.js` as
the main code, plus the `SkyscraperOneSidedComponent` segment. Each group is
one line: cell 0 the outside clue, the rest the line read inward. The line may
bend and may repeat a digit, and it needs no clue at its far end. Leave a clue
cell blank (`given: false`) to make it interactive; mark it given to show it.

To use the whole grid as an interactive-outside frame instead (see
`../../docs/patterns.md`), add a custom global constraint and paste
`main-global.js` as the main code, plus the `SkyscraperPairComponent`
segment.

## Timing

### Empty-line guard, raw masks, cheaper hot path (#455)

| 2026-09-19 | v2026.08.14-d47fc4b | skyscraper | 7600ms | 7300ms | 0.96 | FAIL |
| 2026-09-19 | v2026.08.14-d47fc4b | skyscraper after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP

`just time skyscraper --ring-clues --board PUZZLE_LINK_pre455.txt`, 3 reps per
arm, non-deterministic solve off. The baseline file is not committed: it is
`main`'s link from before this change, recreated with
`git show 532abd2:examples/skyscraper/PUZZLE_LINK.txt >
examples/skyscraper/PUZZLE_LINK_pre455.txt` (the committed link is rebuilt with
the new code, so it has no candidate to swap in). The change adds no deduction
(soundness: 0 violations; update-strength: 0 weaker cells), so the `NO SHIP`
line reads the 0.9x deduction rule; the bar it answers to is the no-deduction
bar, 1.1x or under (`../../docs/real-app-timing.md`). The cold row, 0.96x,
clears it; the after-logical row is 0 ms on both sides and places no
constraint.

### One line-kind gate across the components (#360)

| 2026-09-16 | v2026.08.14-d47fc4b | skyscraper | 7700ms | 7800ms | 1.01 | FAIL |
| 2026-09-16 | v2026.08.14-d47fc4b | skyscraper after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP

`just time skyscraper --ring-clues`, 3 reps per arm, non-deterministic solve off. The candidate reads its
line kind through `_shared/line-kind.js` instead of a per-file gate and adds
no deduction (the soundness harness output is byte-identical), so the `NO
SHIP` line reads the 0.9x deduction rule; the bar it answers to is the
gate-change bar, 1.1x or under on both rows (`../../docs/real-app-timing.md`),
and it clears it.

### Removing the per-side count (#404)

| 2026-09-10 | v2026.08.14-d47fc4b | skyscraper | 8300ms | 7700ms | 0.93 | PASS |
| 2026-09-10 | v2026.08.14-d47fc4b | skyscraper | 8100ms | 7900ms | 0.98 | FAIL |
| 2026-09-10 | v2026.08.14-d47fc4b | skyscraper | 8400ms | 8000ms | 0.95 | FAIL |
| 2026-09-10 | v2026.08.14-d47fc4b | skyscraper after-logical | 0ms | 0ms | — | NO TIME |

`just time` printed `two-row rule: NO SHIP` on all three runs, as it does for
every change that adds no deduction: that line reads the 0.9x deduction rule,
and each row's own PASS/FAIL is that row's 0.9x result alone
(`../../docs/real-app-timing.md`). The bar this change answers to is the gate
bar below.

Baseline is the shipped link with `SkyscraperSideComponent` on it; the
candidate is the same board with that component's `update` neutered (an early
`return`, nothing else touched), built by `just time skyscraper --ring-clues
--component SkyscraperSideComponent`. 3 reps per arm, non-deterministic solve
off, three whole runs. Off is 2-7% faster and the sign never flips. The
after-logical row read 0ms on both sides in every run, so it places no
constraint. The three runs were timed against the shipped link as it stood
before #399 renamed the interior's houses (9,426 chars); that change moved no
deduction, and this branch's links are the #399 boards rebuilt without the
component.

Removal adds no deduction, so the bar it has to clear is the gate bar, **≤
1.1x on both rows** (`../../docs/real-app-timing.md`, #197) — it clears it on
every run, and the first run clears the 0.9x deduction bar outright.

Two more readings agree. The mock probe's goldens
(`recovery-probe.test.mjs`, including `gen.json --search --only=ours`) came
back **byte-identical** with the component gone: it pruned nothing the
two-clue DP had not already pruned. And the shipped 9x9 link fell from 9,458
to 8,276 chars, **-1,182 (-12%)**.

This reverses the #135/#129 row in `OPTIMIZATION_LOG.md`, which recorded a
wash and kept the component as a correctness rule. That row was measured on an
older board and before the #336 uncached-gate fix, and its numbers were never
written down.

| 2026-08-27 | v2026.08.14-d47fc4b | skyscraper | 300ms | — | — | BASELINE |
| 2026-08-28 | v2026.08.14-d47fc4b | skyscraper | 2700ms | 3700ms | 1.37 | noise |
| 2026-08-28 | v2026.08.14-d47fc4b | skyscraper | 2700ms | 2300ms | 0.85 | noise |
| 2026-08-28 | v2026.08.14-d47fc4b | skyscraper | 2000ms | 1900ms | 0.95 | noise |
| 2026-08-28 | v2026.08.14-d47fc4b | skyscraper 10x10 | timeout (no deduction, `MAXN = 9`) | 100ms (`MAXN = 16`) | — | KEEP |
| 2026-09-09 | v2026.08.14-d47fc4b | skyscraper | 7500ms | 7400ms | 0.99 | KEEP |
| 2026-09-09 | v2026.08.14-d47fc4b | skyscraper (T9 merge) | 8500ms | 8900ms | 1.05 | KEEP |

The three 9x9 rows are the cap lift (`MAXN` 9 to 16) timed against the
shipped board: the constant sizes three scratch arrays and nothing on the
n ≤ 9 path, and the ratios land on both sides of 1, so the 9x9 is unchanged
within the app's run-to-run swing. The 300ms row above is the earlier, easier
board; `34991d9` shipped the harder one.

The 2026-09-09 row is #394, which changes the board rather than a component:
the corners stop being filler givens and a component pins them, and the
interior's rows and columns become named `HouseComponent`s instead of
transparent type-301 cages. No component code changed, so `just time` has no
candidate to build and prints baseline-only rows:

    | 2026-09-09 | v2026.08.14-d47fc4b | skyscraper | 7400ms | — | — | BASELINE |
    | 2026-09-09 | v2026.08.14-d47fc4b | skyscraper after-logical | 0ms | — | — | BASELINE |

The ratio in the table is therefore the committed link *before* the change
against the committed link *after* it -- five interleaved rounds, one rep
each, cold, non-deterministic solve off: 7500ms to 7400ms, 0.99x. Both
after-logical rows read 0ms, so that row places no constraint (the logic pass
finishes this board). No deduction was added, so the bar is 1.1x on both rows.

The second 2026-09-09 row is the same kind of measurement, for the merge of
`origin/main` into #394: T9 (#359) put the shared frame reader on the solve
path, spliced into every global backend, and every link was regenerated again.
So the 0.99x above no longer stands as evidence and this replaces it. Committed
link before the merge against committed link after it, same protocol: 8500ms to
8900ms, **1.05x**, inside the 1.1x bar. The reader does cost a little -- the
post link was slower in four of the five rounds, so the ordering is real and not
swing -- and the whole-board medians moved from 7400ms to 8900ms between the two
sessions, which is machine state, not the change: the pre-merge link measured
8500ms in the same interleaved session that read the post-merge one at 8900ms.
`just time skyscraper --ring-clues` still prints baseline-only rows here, for
the same reason as above, and read 8900ms / 0ms.

The rounds were interleaved, one rep per variant per round, for the reason
`docs/real-app-timing.md` gives under "Protocol".

The 10x10 row (`PUZZLE_LINK_10x10.txt`, `gen_10x10.json`, 2x5 boxes, 12 givens,
20 shown clues) is the size that lifted the line cap from 9 to 16: with the
cap the component yields nothing above 9 and the app finds no first solution
inside its limit; with the DP it proves the board unique in 0.1 s, 3/3 reps.
The app accepts `maxDigit` 10 without complaint.

### Against the app's built-in Skyscraper constraint

| 2026-09-08 | v2026.08.14-d47fc4b | skyscraper (ours) | 8300ms | no first solve in 300s (built-in `503`) | — | capability |
| 2026-09-08 | v2026.08.14-d47fc4b | skyscraper after-logical (ours) | 0ms | no first solve in 300s (built-in `503`) | — | capability |

SudokuMaker ships a native Skyscraper constraint (document type `503`), whose
clues are data rather than cells the solver fills. On the identical board — the
same 20 clues at the same positions, the same 7 interior givens — it finds no
first solution inside the app's 300 s limit, cold or after the app's own logic
pass. A capability row, not a ratio: one arm produced no number, so none was
invented. The direction is a tautology, not a discovery: our component reads
both ends of every line, so its deductions are a strict superset of one-sided
propagation, and the blank ring ends are functions of the line rather than extra
information — the built-in board is the same puzzle with the same unique
solution. What the run buys is the bound: the gap crosses 300 s. The board and the rule were both proved identical first (the app
returns `unique` in 0 ms on our solution grid under its own constraint), so the
DNF is search cost and not a contradiction. Full method, the mapping from the
constraint's `outerCell` indices to our clue labels, and the link:
`../../docs/research/skyscraper-builtin-constraint-baseline.md`.

### The uncached gate (#336)

| 2026-09-04 | v2026.08.14-d47fc4b | skyscraper | 8600ms | 9200ms | 1.07 | gate: PASS |
| 2026-09-04 | v2026.08.14-d47fc4b | skyscraper after-logical | 0ms | 0ms | — | NO TIME |

`gateOpen` used to cache its whole answer, including "the line's candidates
union to {1..n}" — a fact about one search node, on an object every search node
shares. The latch survived the backtrack to a state where the line had regained
a 0, and the DP then read that line as a permutation of 1..n. Both gates here
now re-ask the union every call and cache only the structural
`getCellsCanHaveRepeats` half. It adds no deduction, so the bar is **≤ 1.1× on
both rows**; the after-logical row times nothing on this board, so the cold row
decides. Two runs: 1.10 and the recorded 1.07.

### The gate change (#240)

| 2026-08-30 | v2026.08.14-d47fc4b | skyscraper (previous PUZZLE_LINK.txt) | 8200ms | 8300ms | 1.01 | gate: PASS |
| 2026-08-30 | v2026.08.14-d47fc4b | skyscraper (previous PUZZLE_LINK.txt) after-logical | 0ms | 0ms | — | NO TIME |

Moving the DP's stand-downs into a full-house gate adds no deduction, so the
gate bar applies: **≤ 1.1x on both rows** (`docs/real-app-timing.md`, #197).
The cold row lands at 1.01x and the after-logical row times nothing on either
side, so it places no constraint. `just time` prints `two-row rule: NO SHIP`
because that line reads the 0.9x deduction rule, not the gate rule.

Baseline is the previously committed 9x9 link, timed via `--board`: the shipped
`PUZZLE_LINK.txt` now carries the gated component, so timing against it would
compare the change with itself.

### The cell-id coercion (#276)

| 2026-08-31 | v2026.08.14-d47fc4b | skyscraper | 7800ms | 7200ms | 0.92 | gate: PASS |
| 2026-08-31 | v2026.08.14-d47fc4b | skyscraper after-logical | 0ms | 0ms | — | NO TIME |

`main-global.js` now coerces every cell id it derives from the board size with
`| 0`. A cell id built that way is numerically equal to the id a drawn group
carries and compares `===` to it, but the app's solver reads candidates through
it more slowly until it is a plain integer again. The fix adds no deduction, so
the gate bar applies: **≤ 1.1x on both rows**. The cold row lands at 0.92x and
the after-logical row times nothing on either side, so it places no constraint.
The probes that found this, and the full before-and-after, are in
`examples/numbered-rooms/README.md` under "What it actually was (#276)".
Baseline is the committed link before the coercion, candidate the same board
with it, 3 reps, arms interleaved.

### The local board (#240)

| 2026-08-30 | v2026.08.14-d47fc4b | skyscraper (PUZZLE_LINK_6x6_local.txt) | 1700ms | — | — | BASELINE |
| 2026-08-30 | v2026.08.14-d47fc4b | skyscraper (PUZZLE_LINK_6x6_local.txt) after-logical | 600ms | — | — | BASELINE |

The running cap was a new component on a new board, so there was nothing to
compare it against and the candidate was byte-equal to the baseline: baseline
rows only, which is what `docs/real-app-timing.md` says such a run prints.
Those two rows are the baseline the one-sided DP below beat.

The 9x9 local board (`PUZZLE_LINK_local.txt`) has **no ratio row**, and none has
been invented. `just time skyscraper --ring-clues --board PUZZLE_LINK_local.txt
--component SkyscraperOneSidedComponent` raises "app-solve.mjs got no timed
reps" on the **baseline** probe: with the running cap the app finds no first
solution inside its 300 s limit. The board is carved to CP-SAT minimality —
6 interior givens, 17 interactive clues — and the running cap alone does not
close it. That is the same symptom as **#116** on a different board. The 6x6
local twin exists for exactly this reason and carries the rows above. What the
one-sided DP does on the 9x9 board is a capability row, below.

### The one-sided DP (#241)

| 2026-08-30 | v2026.08.14-d47fc4b | skyscraper (PUZZLE_LINK_6x6_local.txt) | 1600ms | 0ms | 0.00 | PASS |
| 2026-08-30 | v2026.08.14-d47fc4b | skyscraper (PUZZLE_LINK_6x6_local.txt) after-logical | 600ms | 0ms | 0.00 | PASS |
| 2026-08-30 | v2026.08.14-d47fc4b | skyscraper (PUZZLE_LINK_local.txt) | no first solve in 300s (running cap) | 5100ms (one-sided DP) | — | KEEP |

`two-row rule: SHIP`. The DP replaced the running cap in the local line
component: on the 6x6 local board the app finishes without searching at all,
both rows at 0ms against a searching baseline. Command:

```sh
just time skyscraper --ring-clues --board PUZZLE_LINK_6x6_local.txt \
  --component SkyscraperOneSidedComponent
```

`--component` names the component to follow, because skyscraper's global board
registers the two-clue DP and its local boards register this one; without it
the driver follows `example.toml`'s `timed_component` and would time an edit
the local board does not run (`docs/real-app-timing.md`).

The baseline in both ratio rows is the link as it stood before this change, on
the same board, when the component was still named `SkyscraperRunningCapComponent`.
Every link has since been rebuilt from its `gen_*.json` seed and carries the DP
under its new name, so the command above now compares the change with itself.

The third row is capability, not a ratio: on the 9x9 local stress board the
running cap gets no first solution inside the app's 300 s limit, and the DP
proves the board unique in 5.1 s, 3/3 reps (`first 4700ms  unique 400ms`).
Read alongside the `MAXN` row above, which is the same kind of row.

`just time skyscraper --ring-clues` on the shipped board (candidate byte-equal
to baseline, so only a BASELINE row prints) read 7400ms cold, 0ms
after-logical on the same day. See `docs/real-app-timing.md` for the protocol.

Earlier verdicts (#128, #133–#137) and their numbers: `docs/research/` and the
commit history; #137 (exact line DP, kept) is `docs/research/137-exact-line-dp.md`.
