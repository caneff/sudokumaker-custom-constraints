# Fillomino

Divide the grid into orthogonally connected **regions**; every cell of a region
of `k` cells holds the digit `k`; two distinct regions of the same size may not
touch orthogonally. No houses, no rows, no boxes — fillomino is not sudoku, so
this example's rules text carries no sudoku sentence, and the shared layout
checker exempts it (`rules_prefix = "none"` in `example.toml`). It is also a
whole-grid constraint with no drawn groups, so its links ship `main.js` alone and no
local board (`lanes = "single"`).

Spec #303, on map #277. Tickets #305 (the example scaffold and **rung 1**),
#308 (**rung 2**, the growth test), #312 (**rung 2.5**, the bound made cheap)
and #309 (**rung 3**, cut starve). The ladder is complete.

## What the component deduces

One whole-grid `update`, with one setup pass before the search (rule 8 below). Each
`update` call makes one grid scan, `findIslands`, that
finds the **islands** — a maximal connected set of placed cells of one digit.
Two adjacent cells holding `k` lie in one region, so an island of digit `k`
with `p` cells sits wholly inside one region and that region needs `k - p` more
cells. Rules 1-5 run per island and rule 6 once per digit; the numbers are the
ones the component's header comment uses. The only thing carried between calls
is rule 6's memory of the last call (below).

Once per call, before any of those (`cellCountRule`):

7. **Counting empty cells** — `p` placed `k`'s lie in at least `p / k` regions,
   rounded up, of `k` cells each, and regions share no cells, so what the placed
   digits still need adds up over the digits. More than the empty cells left is
   a dead branch. A digit with nothing placed needs `k` empty cells on top, so
   when they are not there no empty cell can be `k`. This is what keeps a wide
   digit range cheap: a high digit fills a lot of cells, and two high digits
   soon cannot both fit.

Per island, in order (`islandRules`, then `neededCellsRule`, then `exitRules`):

1. **Too big** — an island of more than `k` cells holding `k` is a dead branch.
2. **Finished** — an island of exactly `k` cells is a finished region, so every
   empty cell touching it loses `k`.
3. **Room to grow** (`roomToGrow`) — a 0-1 breadth-first search out of the
   island. A cell already holding `k` costs nothing to enter, an empty cell
   that still allows `k` costs one step, and the budget is the `k - p` empty
   cells the region can still take. The room is a superset of the region. A
   room under `k` cells is a dead branch; a room of exactly `k` cells *is* the
   region, so every empty cell in it holds `k`.
4. **Cells the region can't do without** (`neededCellsRule`) — take an empty
   cell of the room and search again without it. If that covers fewer than `k`
   cells the region cannot avoid the cell, since the region would otherwise be a
   subset of a set under `k` cells. So the cell is in the region and holds `k`.
   A bottleneck shortcut, `cellsRegionCanSkip`, clears most cells before any
   second search (below). ISOFILL's *strand* half does not come along: two
   islands of one digit need not share a region (transfer doc §4).
5. **Exits** (`exitRules`) — an exit is an empty cell beside the island that
   still allows `k`. `M` is the exit plus every island of the digit it touches;
   if the exit held `k`, Lemma A puts them all in one region. So the exit loses
   `k` when `|M| > k`, or when the 0-1 search out of `M` with budget `k - |M|`
   covers fewer than `k` cells (no such region exists). And when one exit is
   left, the region has to grow through it, so that cell holds `k`.

And once per digit, over the whole board:

6. **Pockets too small** (`smallPocketsRule`) — the cells that allow `k` (empty
   cells listing `k`, plus cells holding `k`) split into orthogonally connected
   pockets. A `k`-region is connected and lies inside one of them, so every
   cell of a pocket under `k` cells loses `k`. This is the only rule that
   reaches a **silent region** — a region with no placed cell in it — because
   every other rule starts from an island.

And once before the search starts (`initialize`):

8. **Trying each digit** (#882) — on a private copy of the board, place each
   candidate, largest digit first, run `update` until nothing changes, and remove
   the candidate if the rules break. Sweeps repeat until a sweep removes nothing,
   100 tests in a row remove nothing, 40,000 `update` calls are spent or the board
   breaks; then the removals are yielded. A test the call limit cuts short proves
   nothing and removes nothing. `## Timing` has the numbers.

Rule 5's `M` tests are #308's growth test at frontier scope, rule 6 is the
bound #308 paired it with, and rule 4 is #309's rung 3. The sections below keep
the rung numbers the timing tables use.

### The bottleneck shortcut — rung 3, #309

`cellsRegionCanSkip` (the dominator filter of the rung tables) transfers from
ISOFILL (`IsofillComponent.js`, #258) unchanged: it
is a statement about reachability alone and never reads a digit or a region
count. One breadth-first search from the island, with each reached cell's
**bottleneck** (the nearest cell every shortest route to it passes through),
answers every empty cell at once — a cell stays reachable at its own distance
without `y` whenever `y` is not on its chain of bottlenecks, so the room
without `y` keeps at least (cells reached) − (cells behind `y`). The shortcut
only ever *clears* a cell; whatever it does not clear pays for a second search
of its own.

One thing had to be said differently here. The shortcut's search is the
**unit-step** one, not the room's 0-1 one, because bottlenecks need layers a step
apart. Every path costs at least as much in unit steps as in 0-1 steps, so the
unit search is a subset of the 0-1 room and its count is a lower bound on it —
which is the direction the shortcut needs. A looser bound clears fewer cells and
costs a search; a bound the wrong way round would clear a cell the region needs.

Every test in the pass reads **one** snapshot — that island's extent, that
room, that allowed row — so the needed cells are collected and yielded together at the
end, and the island's rules stop there for the call. Yielding inside the loop
would place a `k` beside the island and leave every later test, and the exit
rules, reading an island a deduction out of date. That is the same trap
the vendored baseline falls into (see *Reading a live island* below).

### The pocket rule made cheap, not smaller — rung 2.5, #312

The pocket rule (rule 6) is the one rule bounded by the **board** rather than by the digit,
and #308's ablation proved its answers cannot be trimmed: every capped, gated
and merge-less variant either threw the wins away or changed the fixpoint.
So #312 left the answers alone and cut the cost, under one bar — the fixpoint
stays **byte-identical**, asserted both directions against rung 2 as shipped.

What ships is **dirty pockets**. `digitsNow[i]` is cell `i`'s allowed-digit
bitmask — the digit it holds, or its candidates — read once per cell per pass
instead of once per `(cell, digit)` pair, and diffed against `digitsBefore`,
the row the last completed pass finished on. A pocket whose cells and whose
bordering cells all read the same digits as last time *is* last time's pocket
and last time's verdict already stands, so only the changed cells and their
neighbours seed a flood. On the first pass `digitsBefore` is all `-1`, so
every cell seeds one.

A **snapshot, never a dirty flag**: the solver gives no backtrack signal, so a
flag set on our own prunes goes stale the moment the search restores a
candidate, where a diff against the previous pass's codes cannot. `prev` is
written only after the last yield, so a pass the solver abandons half-way
leaves the older snapshot in place and the next pass reads a superset of what
moved. `update-strength.test.mjs` carries the check that hazard needs: one
instance driven over 400 unrelated states has to settle each exactly where a
fresh instance does.

Measured as the pocket rule's share on top of the same component with it cut
out: **81% → 20%**, and 0.66× the component's local time. Two other
optimizations were built to the same bar, proved fixpoint-identical, and
dropped on the clock — **pockets at quiescence** (1.30×: the island rules already
quiesce in about one pass, so deferring the pocket rule buys no pocket passes and pays
for a confirming island pass at every quiet point) and **k-bounded floods**
(1.00×: with dirty pockets the floods are already small, and stopping early
moves work rather than removing it). The numbers and the pass counts are in
`PROGRESS.md`; **bitboards were not built**, and `## Timing` says why.

### Why the growth test is not at full scope

#308 asks for the growth test per **(open cell, candidate digit)** pair, every
open cell on the board. That version was built and timed first. Against the
baseline it wins everywhere; against **rung 1** the clock refused it — 1.00× to
4.86× on the frozen fixtures, worst on the digits-1-12 boards, where the room
budget is widest. #308 names one fallback for exactly that outcome, and this is
it: frontier-only scope plus the per-digit pocket rule. It keeps the
silent-region win — the pocket rule needs no placed cell — and costs one
flood per digit instead of one bounded search per (cell, digit) pair. On this
example's strength fuzz the two scopes prune the same 21084 cells over 600
states. Both sets of rows are in `## Timing`.

**Merge force is not built, and not deferred — it is unsound.** The transfer
doc's §6 box ends "if it covers exactly `k` and stopped there naturally, every
open cell it covers holds `k`". That reading is sound only when the search starts
from a *placed* island, which is rule 3's placement. Started from an open cell, the
budget `k - |M|` already assumes the cell holds `k`, so the conclusion is
conditional on the very thing under test. Smallest counterexample: `k = 1`,
where `M` is the cell alone, the search covers exactly one cell, and the rule
would place a 1 in every open cell that still allows one.

`validate` is one flood over a full grid: every same-digit component's cell
count must equal its digit. The separation rule needs no check of its own —
two regions of size `k` touching would be one component of at least `2k` cells.

Rule statements, soundness arguments and per-call costs are in
`docs/research/fillomino-isofill-transfer.md`, sections 0-3 and 9; the
component cites its section per rule.

### What the ablation settled — the parts are not separable

Rung 2 costs more than rung 1 on some fixtures (`## Timing`), so before shipping
it every separable part was measured on its own: value as the candidates a
variant removes and rung 1 keeps, at a fixpoint, over 600 fuzzed 6x6 states and
760 states fuzzed around the 19 frozen 9x9 grids; cost as component-only wall
time over the same grids. The full table is in `PROGRESS.md`. Four findings, and
they are why the component looks the way it does:

- **The pocket rule is all of the value.** The frontier growth test on its
  own removes exactly rung 1's 7352 candidates against the vendored baseline —
  zero extra, on 1360 states across both board sizes — for 1.79x rung 1's
  component time. Every extra prune rung 2 makes comes from the pocket rule.
- **Rule 5's merge tests still cannot be dropped.** With them removed, the pocket rule
  alone runs 113 cells **weaker than the vendored baseline** and fails the
  strength gate's half one. The rule set is not monotone: a pocket prune can take
  the last exit out from under the one-exit rule, which then never fires.
  The merge tests make no prune of their own here; they repair the hole the
  pocket rule opens. (A real fixpoint difference, not the fuzz harness's 20-pass cap —
  the same number at 400 passes.)
- **Capping the pocket rule by digit was rejected.** The guess was that the wins sit
  in the small digits. The opposite is true: pocket prunes by digit on the 9x9
  fuzz run `{1:300, 2:3174, 3:4597, 4:6283, 5:8734, 6:9581, 7:10966, 8:10721,
  9:13425, 10:9626, 11:8501, 12:9283}` — value **rises** with the digit. Capping
  at 6 does shrink the worst losses (2.09x to 1.26x, 1.61x to 1.11x) but it
  throws the wins away: cap9-seed5 goes 0.03x to 0.93x and cap12-seed16 0.41x to
  1.11x, a 2.4x win turned into a loss.
- **Running the pocket rule only on open-enough boards was rejected.** A gate at 25%
  open cells changes the fixpoint by 228 candidates, at 50% by 4186. A speed
  gate that changes what the component deduces is a different component.

One gate was built and then deleted: cells inside a room that ended at `k` or
more cells provably sit in a pocket of at least `k` cells, so the pocket rule's
flood need not be seeded from them. It is sound and was asserted identical at
the fixpoint, but it skips 9-13% of the pocket rule's *seeds* and none of its
*floods* — a skipped seed almost always sits in a component some other seed
floods anyway — and it measured 1.03x on the local bench with no separable
effect in the app. Deleted rather than shipped: a gate that guards nothing is
code to read at 3am.

What did survive from that pass is one line: `allows` reads
`puzzle.getCandidatesBitMask`, not `puzzle.getCandidates`, which allocates a
fresh DigitSet on every read. The pocket rule calls it once per (cell, digit) pair per
update. Cold against rung 1 on the three worst fixtures: 2.13x to 2.09x, 1.89x
to 1.61x, 1.52x to 1.25x.

### Reading a live island, not a scanned one

`update` yields as it goes, so by the time a later island is reached an earlier
deduction may have placed a digit right beside it. Every rule reads the
island's **live** extent, re-flooded from the scan's seed cell, rather than the
extent the scan recorded. This is not a nicety: the vendored baseline reads the
scanned list as fact and, on a stale under-sized island, its finished rule and its
one-exit rule are both unsound. Driven as published it removes a true value on
about one state in ten of this example's fuzz.

### Not built yet

Tour, cut strand, perimeter flank, budget covering, and the room's outside and
missed-placed readings are dead under fillomino's two-fold indexing and are not
planned. See #284 for each parked rule and its admission bar.

## The board

`gen.json` holds the shipped instance: a 12x12, digits 1-29 board, 41 givens. Chris
chose the grid and clues on 2026-11-04 at cap 16; the cap is 29 since 2026-11-05.
It replaced the 9x9 digits 1-29 board of #310, whose solution
never used a digit above 8 and which the setup pass solved outright. It is
`gen.json` at `a374280` if you want it back; `PROGRESS.md` holds how it was found.
Here the big digits are real: 78 of the 144 cells sit in regions of 15 or 16.

**The cap is 29, and it stays 29.** Chris, 2026-11-05 (#893): "for a normal user to
use SM they cannot through the UI edit the max digit size beyond 9". The link is the
only way a user gets digits above 9, so the cap it carries is the limit they
inherit. Do not lower it to speed up a proof or a timing. The solution is the same
at cap 16 and cap 29 (top digit 16); only the digits the app offers and the proof's
range change. CP-SAT (`generate.solutions`, one worker) finds exactly one solution at
cap 29 in 35 s, and `just verify-fillomino` proves it (38 s, 2026-11-05) and checks
the link's `maxDigit` is 29. Cost of the wider cap, measured 2026-11-05: the setup
pass solves 70 of 144 cells (83 at cap 16, same driver) and stays sound; `just
time-link` of cap 16 against cap 29 refused the cap-29 link: all 3 cold reps timed out
(`app-solve.mjs: all 3 reps hit the 300s per-rep timeout`), and no cap-16 row printed;
box load 19, so the number is not a clean reading. The cap-16 reading on record is
5 of 6 cold reps closed at 51-58 s. Reported, not gated.

**The app gives no verdict at its default settings.** With non-deterministic solve
on, which is the default a viewer gets, all 10 reps stopped at the app's time limit
with no first solution. With it off, the app closed the cap-16 board in about 50 s, close
to that limit, and a loaded box can miss it (*The 12x12 board* under *Timing*). At
cap 29 the only reading is the 2026-11-05 timeout under *The board*, so the cap-29
app time is not known. Chris shipped it knowing this: the
uniqueness claim rests on CP-SAT, which shares no code with the component.

How it was made, all at digits 1-16 (the board then moved to cap 29, above):

- **Grid.** `generate.sample` at side 12, cap 16, seed 4, on one worker with a 120 s
  limit per solve. A cap above the side forces a pin above the side, so a region of
  13-16 cells has to exist. 2 of 8 seeds gave a grid; 22 of 24 solves timed out.
- **Offline strip.** `stripOffline` from the full grid in nine orders gave 42-52
  clues. Tightening the best set at 300,000 nodes a trial gave 41.
- **CP-SAT walk.** `generate.unique` on that set less each clue, 300 s a solve: 1
  clue cut, to 40; 28 proved needed; 12 no verdict, so kept.
- **The 41st clue.** The app reaches no verdict on the 40, so one clue went back.
  The setup pass's solved count ranked the 104 possible clues and the app judged 35
  of them. Chris chose cell 74, the only one between the 400 ms boards and the
  timeouts, as the hardest board the app still closes. See the table under *The
  12x12 board*.

CP-SAT proves the clue set has exactly one solution, no timeout:

```
uv run examples/fillomino/generate.py unique examples/fillomino/gen.json
unique
```

(About 95 s on a loaded box, 2026-11-04, at cap 16; 35 s at cap 29, 2026-11-05.) No gate suite reads this `gen.json`
but the harness's small shipped-board fuzz: `update-strength.test.mjs` and the
rest run on the pinned 9x9 grid, so a new board changes no gate time.

Rebuild the link:

```
uv run examples/fillomino/build_link.py
```

## Share checklist, walked

`docs/share-checklist.md`, criterion by criterion, against `PUZZLE_LINK.txt`
as it ships. This is the record the checklist asks for; re-walk it whenever
the board or the rules text changes. Last walked against the 12x12 board,
2026-11-04; re-walked at cap 29, 2026-11-05 (rules text, uniqueness and the link's
`maxDigit` changed; the clue set did not).

**Free gate** — `just check-full` green: layout, lint, probe goldens, soundness
at zero violations, the never-weaker floor, and `pipeline.test.py`, which drives
the CP-SAT proof, the link decode and the component's offline solve on the
7 x 5, and fails if any of them disagree. This board's own proof is not in the
gate: **`just verify-fillomino`** (38 s at cap 29) proves `gen.json` unique and
checks `PUZZLE_LINK.txt`'s givens; run it before each walk.

The three mechanical criteria, checked by `check_layout.py` on every committed
link in the example (all 53: this board, its annotated twin, the 7 x 5
`PUZZLE_LINK_15g.txt`, 19 `-rung1` + 19 `-rung25` + 9 `-base` frozen
fixtures, the three hunt records):

- **Opens clean** ✓ — 103 non-given cells, every one `{}`. `just verify-fillomino`
  asserts it cell by cell as well.
- **Ring not filled end to end** ✓ — 14 of 44 ring cells hold a given. See
  criterion 3 below for what the ring means on this board.
- **Rules prefix** — **exempt**, and deliberately: fillomino is not sudoku, so
  its `example.toml` says `rules_prefix = "none"` and `build_link.test.py` asserts the
  rules text does *not* open with the sudoku sentence.

1. **Uniqueness proven on the shipped board** ✓ — `generate.py unique` on this
   exact `gen.json`, 35 s at cap 29 (about 95 s at cap 16), no timeout; the run is recorded under *The board*
   above. The gate does not re-prove it:
   `just verify-fillomino` does, by hand, so a changed `gen.json` carries a
   stale proof until that recipe is run.
2. **Rules text stands alone** ✓ — "Fillomino: Place a digit from 1-29 in every
   cell. Orthogonally connected cells with the same digit are regions; the
   number of cells in a region has to equal its digit. Two regions of the same
   size may not touch orthogonally." Three sentences, no repo jargon, no
   component name, and the separation rule stated — a solver who has never seen
   this repo has the whole rule.
3. **Clue set curated** ✓, read the way the criterion says to read it. There is
   no outside-clue ring on this board: fillomino is a whole-grid constraint, so
   the "ring" is just the grid's outer cells and 14 of 44 filled is the clue
   set falling where it falls, not a ring handed over. 41 givens on 144 cells is
   sane for a 12x12. The carve is recorded under *The board*. One given is known
   droppable, on purpose: without the clue at cell 74 the board is still unique (shown at cap 16), and
   the app reaches no verdict even with non-deterministic solve off. It is a
   strip with a CP-SAT walk, not a minimality proof: 12 clues gave no verdict.
4. **Component reads well at its source** ✓ — rewritten for a setter who
   reads some JavaScript (#870). `FillominoComponent.js` opens with the rules,
   defines **island** and **region** once, and lists the eight things it tells
   the solver in puzzle words; each rule's code sits under a numbered comment
   that repeats that explanation, and the two shared files it includes (the
   neighbour and bottleneck helpers in `dominator.js`, the visit marks in
   `stamp.js`) read the same way. The shortcut for rule 4 and the memory rule
   6 keeps between calls each carry a plain note on why they are safe. The
   plain link strips every comment (`minify.py`), so the commentary ships in
   the **annotated twin**, `PUZZLE_LINK_annotated.txt`: the shipped board and
   givens, the embedded code with its comments kept and no lint directive.
   `build_link.test.py` holds it to the shipped code (the same code once the
   comments are stripped) and to no repo words: no file names, tickets,
   door, starve, seal or stamp.

## Paste into SudokuMaker

Make a custom board (any width and height) with digits 1 through the cap. Add a
custom **global** constraint — no group input — and paste `main.js` as the
main code. Add one component segment named `FillominoComponent` with the
component file's contents. Enter the givens.

For a fillomino inside a ring of clue cells, paste `main-ringed.js` instead. No
link here ships it; the combiner (`tools/combiner/`) does.

## Generator

`generate.py` (OR-Tools CP-SAT), grown from the research prototype whose model
`docs/research/fillomino-cpsat.md` records (#280/#288):

```
uv run examples/fillomino/generate.py               # self-check
uv run examples/fillomino/generate.py sample 7      # seed 7, 9x9, digits 1-9
uv run examples/fillomino/generate.py sample 7 9 12 # seed 7, side 9, cap 12
uv run examples/fillomino/generate.py sample 7 7 7 5  # seed 7, 7 wide, 5 high, cap 7
uv run examples/fillomino/generate.py unique examples/fillomino/gen.json
```

Every function takes the `Board` it works on — `Board.of(width,
height=None, *, cap=None)`, where `height` defaults to `width` and `cap` to the longer
side. The board is a value, not module state, so a
process can check two boards without resetting anything between them.

Knobs on `sample(board, seed, pins=4, max_tries=50)`: a `cap` above the longer
side widens the digit range without changing the board size (one pin is then
forced above the longer side so the wide cap actually gets used). `pins` random cells
are seeded with a random digit before each solve — diversity against CP-SAT's
own `randomize_search`, which alone still hands back dull striped grids on
some seeds. A pin combination with no solution, or that solves to a striped
grid, is dropped and retried with a fresh sub-seed, up to `max_tries`.

`unique(board, givens)` wraps the same model's `solutions()` capped at 2 and
raises `TimeoutError` past its `limit` (600s default) rather than returning a
verdict — a timeout is never read as proof. It runs on the reproducible
solver configuration (`sudoku_kit.cpsat`: one worker, seed 0), so a committed
proof gives the same answer on every run; `sample` runs the portfolio, since
what it draws is written to a gen JSON and proved from there.

`app-strip.mjs` strips a sampled grid's 81 (or `side`²) givens down to a
minimal clue set in the live app; the generator itself carries no strip step.

## Tests

- `soundness-harness.mjs` — the invariant: `update` never removes a cell's true
  value. Three fixtures (a pinned 9x9 grid, a 6x6 and the 7x5), 20,000 fuzzed
  states each, plus a 200-state fuzz of the shipped board, so digits above its
  side stay covered; the gate's time does not follow `gen.json`. One directed check per
  rule. The setup pass then `update` on one instance, 200 states per fixture, once as
  shipped and once with the call limit at 25, so the limit lands inside tests.
  About 55 s (53 s and 56 s, 2026-11-04, load average 25), against 49 s before the
  12x12 board and 215 s with it in the gate.
  `FUZZ=80000` for a deep run before a ship.
- `setup-pass.test.mjs` — the setup pass driven as the app drives it, a change
  doing nothing until it is yielded: it solves the 7x5 board to the generator's
  grid, solves all 81 cells of the pinned 9x9 board (`fixture-9x9.json`, a 9x9 grid with digits 1-29) and keeps every true digit,
  yields only after the search ends, stops at both limits, tests
  largest digit first, and leaves a board with broken clues with an empty cell.
- `update-strength.test.mjs` — both halves of the strength gate: on any state
  the component never keeps a candidate the vendored baseline removed, and on
  some state it removes one the baseline keeps. The count alone does not
  separate the rungs (rung 1 already removed 7352 cells the baseline keeps over
  the 600 fuzzed states, rung 2 21084 and rung 3 23432), so half two also carries the
  directed **silent-region demo**: a state with no placed cell anywhere, where
  every baseline rule is idle and the growth test still drops a digit. The
  reference is driven one change per call so every island it reads is freshly scanned; the test header
  says why, with the measured numbers. It also carries the **fixpoint floor**:
  the component must settle on exactly the candidates rung 2 as shipped
  (`ac20771`) settles on, both directions, over 200 states. That is the seam
  #312 worked against. Rung 3 adds a deduction, so the floor is now one
  direction — never a candidate less than `ac20771`, ever — paired with its
  own directed **cut-starve demo**: an island whose walk forks and closes
  again, where the force, the one-door rule, the merge rules and the component
  bound are all idle and cut starve still places two digits.
  Last, the **reused instance** (#312, 400 states): the bound carries a
  snapshot between calls, so one instance driven over a run of unrelated states
  must settle each exactly where a fresh instance does. That is the hazard the
  snapshot introduces and the one the fixpoint floor cannot see — the floor
  builds a fresh instance per state.
- `bound-screen-lib.test.mjs` — the bound screen's library (#327): the
  open-cell-count variant answers as the baseline does, kills a directed state
  no other rule kills, keeps its running counts true across a run of states,
  stays sound, and the screen's loop refuses an empty run and counts a variant
  that disagrees. Alongside it, `bound-screen.mjs` is the committed **screen**
  for a cheap-bound idea: the shipped component and each variant solve the 19
  frozen fixtures offline and the screen prints nodes, passes and time per
  fixture. Run `node examples/fillomino/bound-screen.mjs` (about 3 min, one
  core; `--reps N` sets the best-of count). A new idea is a source patch and a
  key in `bound-screen-lib.mjs`'s `loadVariants`. The #327 run is in
  `OPTIMIZATION_LOG.md`.
- `build_link.test.py` — the committed component reproduces `PUZZLE_LINK.txt`
  exactly, and `--component` / `--board` change only the component's code.
- `fixture.test.mjs` — the gate's fixtures are pinned: `fixture-9x9.json` is the
  9x9 grid with digits 1-29, and only a listed few files read `gen.json`.
- `pipeline.test.py` — the chain on the 7x5: CP-SAT proves the clue set; the link
  decodes with every non-given cell empty; the component solves that clue set
  offline out of the link and must land on the grid. What only this test covers
  is that the three agree on one board. About a second. The shipped board's proof
  and link check are `verify.py`, **`just verify-fillomino`** (38 s at cap 29, by
  hand): the offline scorer has no setup pass and spends 3,000,000 nodes on that
  board with no verdict, so no gate solves it end to end; only the app does. The
  generator arm (a sampled 9x9 grid proved unique) is `generate.self_check()`'s.
- `generate.test.py` — the generator's acceptance criteria, including that a
  dropped grid (no solution, striped, or a uniqueness solve that timed out)
  logs its seed and clue set instead of vanishing.

## Minimum givens — the strength headline

#303's headline for solving strength is *the fewest givens the component still
closes a board from*, run once over the fixture set. **27**, on the frozen
9x9 digits-1-12 boards cap12-seed3 and cap12-seed4.

Method: the **offline strip** (`hunt.mjs strip`, HUNT.md) at seed 7 over the
19 frozen fixtures — the same greedy walk `app-strip.mjs` runs in the app, with
the app swapped out for the offline scorer, whose only propagator is the
shipped `FillominoComponent.js`. The walk starts from the full grid and keeps a
removal only when the board still closes, so the count is the clue set this
component needs on that grid, not the fixture's own. An offline number ranks;
it is not an app claim (`docs/real-app-timing.md`).

    for f in examples/fillomino/timing-fixture-*-rung25.txt; do
        node examples/fillomino/hunt.mjs strip "$f" /tmp/$(basename "$f" .txt).json 7
    done

**18 of 19 boards.** Spread 27–37, median 30. The nineteenth, cap9-seed3, is
the board HUNT.md already names: it spends the scorer's default 200,000-node
budget and scores `capped`, so the strip has no verdict to strip against and
refuses to start. A spent budget is not an answer.

For reference, the 9x9 that shipped until 2026-11-04 carried **28** givens, cut by
the *live* strip under the same component — the same neighbourhood, from a
different grid and a different stripper.

## Timing

From *The setup pass* to the end of this file, every record was measured on the 9x9
digits 1-29 board that shipped until 2026-11-04 (`gen.json` at `a374280`), so "the
shipped board" there means that board. *The board* and the checklist walk mean the board in `gen.json` now; *The 12x12
board* is its cap-16 record.

### The 12x12 board (2026-11-04)

The shipped board at cap 16 (it ships at cap 29 since 2026-11-05, *The board*; this
table is the cap-16 record), recorded app v2026.10.05-a3aef4c, `app-solve.mjs`, unique wherever
a verdict came. CP-SAT reads `unique` on this exact `gen.json`.

| settings | reps | result |
| --- | --- | --- |
| non-deterministic solve off, cold | 6 | 5 closed, 51-58 s; 1 stopped at the app's limit, load about 15 |
| non-deterministic solve off, after logical | 3 | about 50 s |
| non-deterministic solve on, the viewer's default | 10 | stopped at the app's limit, no first solution |

The limit is about 60 s, so there is little margin, and a loaded box can tip even
the first row: `just time fillomino` may read a DNF rather than a number. Load was
7-16 on the first two rows and about 20-27 on the third, so the third is not a clean
comparison, though 10 of 10 is more than load is likely to explain.

**The choice of clue moves the time a long way.** The setup pass on the same 40 clues
plus each possible 41st, one cold rep, non-deterministic off, 35 of the 104 boards.
The other 69 sit at 63-64 cells:

| cells the pass solves, of 144 | boards | app |
| --- | --- | --- |
| 98-101 | 3 | 300-400 ms |
| 83 | 2 | cell 74 (shipped) about 51 s; the other stopped at the limit |
| 63-82 | 30 | stopped at the limit |

Nothing landed between 400 ms and 50 s. No clue here makes the pass solve 84-97
cells. On the 40 clues alone the pass solves 63 cells and the app stops at its limit
in all 6 reps. Turning off the pass's dry-test and call limits does not change 63, or
the 98 of the fastest 41, so the limits are not what stop it. A 41-clue set with
cell 73 instead reads 300-400 ms cold and 200 ms after logical, and is what to take if
a viewer needs a verdict at any cost in hardness.

### The setup pass (#882)

`just time fillomino`, 3 reps, a deduction added, against the link before the pass:

| date | app version | fixture | baseline | candidate | ratio | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-11-03 | v2026.10.05-a3aef4c | fillomino | 4600ms | 100ms | 0.02 | PASS |
| 2026-11-03 | v2026.10.05-a3aef4c | fillomino after-logical | 0ms (void) | 0ms (void) | — | NO TIME |

`two-row rule: SHIP`. Both after-logical 0ms readings are void: the old settle test
called the pass done mid-pass, recorded under *The cell count and digits 1-29*, where
the link before the setup pass did not finish in 300 s when re-measured. That row ran on the
pass before its review round, which changed no deduction. The final link against the
link before the pass, `just time-link`, did not give a row:

    time-link: app-solve.mjs: .scratch/old/PUZZLE_LINK.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)

The final link alone, `app-solve.mjs`, 3 reps: 100ms cold, 0ms after logical, unique on
all 6.

The rebuilt `PUZZLE_LINK.txt` in the recorded app, 2026-11-03:

| run | result |
| --- | --- |
| full solve, non-deterministic solve on, 20 reps | 100ms and unique on all 20, against 3.9-42.3 s, median 19.5 s, without the pass |
| AutoStep, default settings, 5 reps | finished on all 5, the app reading 0.2-0.3s |
| `PUZZLE_LINK_annotated.txt`, full solve, 3 reps | 100ms, unique |
| `PUZZLE_LINK_15g.txt`, full solve, 3 reps | 0ms, unique |

The pass on the shipped board, in Node: 676 tests, 297 removals, 1,654 `update` calls,
63-90 ms, 81 of 81 cells solved, and the grid matches `gen.json`.

**The limits.** The 100 is a fixed value, by Chris's ruling, and it comes from 9x9
boards only: their longest run of tests removing nothing was 74 where the pass
finished (75 counting the test that ended it, as the older record below does). A bigger sparse unique board was never reached, so a board that size may stop
before it has found all it could; that costs search time and never soundness.
`cap12-seed11` is the committed board it stops early on: 48 cells at the limit, 49
without it. The 40,000 was the prototype's cap; the shipped board spends 1,654 of it.

**What this costs a setter.** In-app timing of a board built with the pass no longer
shows how hard the board is, since this one now reads 100ms. `hunt-lib.mjs` does not load
`initialize`, so offline scores stay as they were. To time a board's hardness in the app,
build a link without the pass: copy `FillominoComponent.js` to `.scratch/nopass/`, keeping
the name, rename `initialize` in the copy, link `.scratch/_shared` to `examples/_shared`
for the copy's includes, and run `build_link.py --component <copy> --out <file>`, adding
`--board <link>` for another board. That link of the shipped board reads 4500ms cold,
median of 3.

A board only the tests can break now fails as the solver sets it up, not in the search.
From reading the bundle, verbose solving then says "This puzzle is broken." without
"unable to satisfy Fillomino", because `initializeComponent` adds no reason; not seen in
the app. The result is the same.

### The cell count and digits 1-29

Rule 7 against the committed link, the shipped board at digits 1-9 (`just
time fillomino`, 3 reps, a deduction added):

| date | app version | fixture | baseline | candidate | ratio | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-11-02 | v2026.10.05-a3aef4c | fillomino | 5000ms | 3200ms | 0.64 | PASS |
| 2026-11-02 | v2026.10.05-a3aef4c | fillomino after-logical | 0ms | 0ms | — | NO TIME |

`two-row rule: SHIP`. Then the shipped 1-29 link against the 1-9 link it
replaces (`just time-link`, interleaved, 3 reps):

| date | app version | fixture | 1-9, no rule 7 | 1-29, rule 7 | ratio |
| --- | --- | --- | --- | --- | --- |
| 2026-11-02 | v2026.10.05-a3aef4c | shipped board, cold | 4900ms | 5000ms | 1.02 |
| 2026-11-02 | v2026.10.05-a3aef4c | shipped board, after-logical | 0ms | 0ms (void) | — |

One rep each, `app-solve.mjs`, the same clues at other ranges:

| digits | without rule 7 | with rule 7 |
| --- | --- | --- |
| 1-12 | 6400ms | 3500ms |
| 1-16 | 8400ms | 3900ms |
| 1-29 | 10800ms | 4300ms |

The 7x5 board (`PUZZLE_LINK_15g.txt`) reads 0ms on both sides of `just time-link`, cold and after logical, the measurement floor.

The app's own solver in Node shows no such gain: 11.0 s to 11.9 s at 1-29, one
rep (`bundle-solve.mjs` with its single-digit guard taken out, in `.scratch/`).
Why the browser and Node differ here is not settled. The browser is the number
on record (`docs/research/429-headless-solver-calibration.md`).

The digit pad reaches 29 on its fourth screen, and a 29 entered there fits its
cell (recorded app, 2026-11-02). `generate.py unique` proves the clues unique at
1-29.

**The logical solver stalls at wide digit ranges, and the component is not why.**
Everything from here to *Timing a frozen fixture now* was measured before the setup
pass shipped, so "shipped" there means the component without it.
The AutoStep button on the shipped clues, recorded app, 2026-11-03, one rep unless
noted:

| digits | default settings | "Unorthodox naked pairs/triples/etc." off |
| --- | --- | --- |
| 1-9 | 0.5s | |
| 1-16 | 0.7s | |
| 1-20 | 2.5s | |
| 1-24 | 8.0s, then unfinished at 90s | 1.2s |
| 1-25 | 16.3s | |
| 1-26 | unfinished at 90s | |
| 1-29 | unfinished at 300s; then 1.1s and unfinished at 120s twice | 0.7-1.4s, 5 reps |

Without rule 7, 1-29 is also unfinished at 300s. At 1-24, timers inside `update`
read about 290 ms of the first 5.2 s, over 4,312 calls. The cost is
`UnorthodoxNakedSetLogicStep` (`bundle.claude.js:2634`): for each set size from 2 to
half the digit count it walks every combination of the open cells with that few
candidates, and only then asks whether they see each other. `Solver.step` (`bundle.claude.js:8398`) returns after each
change and starts the list again, so the walk repeats before every by-contradiction
removal. The timings vary because the app's logical solver runs with randomness on.
The step is on by default, and the setting belongs to the viewer: the link cannot
carry it, and a component cannot reach it.

The after-logical rows at 1-29 under *The cell count and digits 1-29* are void.
`solveLogically` (`examples/_shared/app-dom.mjs`) used to call the pass settled when
the board stopped changing for three samples 500 ms apart, and in this stall the board
went quiet for 56 s or more with the solver still running, so those 0 ms rows started
mid-pass. It now waits for "Stop solving" to be gone for three samples (#881).
Re-measured, recorded app v2026.10.05-a3aef4c, 2026-11-03, `app-solve.mjs
--after-logical`:

| link | result |
| --- | --- |
| 1-29 before the setup pass (`a374280`), 1 rep | the logic pass did not finish in 300 s: no time |
| shipped 1-29 (`f3a566a`, with the setup pass), 3 reps | the pass finished; 0 ms after it, unique on all 3 |

**Wider deductions did not help.** A scratch test asked rule 5's question of every
empty cell, not only the exits, and extended rule 7's count to digits already placed.
Three reps each at 1-29, default settings, 120 s limit: both rules 0 of 3 finished
(one earlier run took 6.4s), rule 7's count alone 1 of 3 (2.3s), the shipped link 1
of 3 (1.1s). Contradiction steps with the step off: 132 and 123 against 129, so
neither rule replaces them, and the full solve read 6200ms against about 5000ms, one
rep. Not shipped.

**Pruning later does help.** The walk only takes cells with at most half the digit
count in candidates, and rules 6 and 7 push cells under that early. A scratch test,
not shipped, with the same clues and digits: rules 6 and 7 leave empty cells alone
until at most T cells are empty. Placed cells still break the board as before.
Default settings, 30 s limit, at 1-29:

| T | logic finished | full solve |
| --- | --- | --- |
| 16 | 3 of 3 | 14.0s |
| 20 | 3 of 3 | 13.1s |
| 24 | 3 of 3 | 10.3s |
| 28 | 5 of 5 | 8.0s |
| 30 | 15 of 15, 0.7-1.2s | 4.9s, 5 reps, interleaved |
| 32 | 5 of 5, one at 23.9s | 6.3s |
| 34 | 4 of 5 | 4.7s |
| 36 | 4 of 5 | 6.0s |
| 40 | 0 of 5 | 4.5s |
| shipped | 1 of 4 | 4.4s, 5 reps, interleaved |

Only T = 30 and shipped were interleaved on a quiet machine, so the other full-solve
times are not comparable with them or each other. T = 30 is 1.11x on the full solve,
one step over the 1.1 limit. It is one board's value, and no other board has run.

**A component can get past the stall.** The prototype of what #882 shipped (*The
setup pass*, above): `initialize` runs
one by-contradiction pass on a private copy of the board, feeding the component's
own `update` a stand-in `puzzle` (`hasValue`, `getValue`, `getCandidatesBitMask` and
the two removal calls), capped at 40,000 `update` calls, then yields what it removed.
Changes made there come before the app's step list, so the walk has nothing left to
search. Recorded app, 2026-11-03:

| board | with the prototype | without it |
| --- | --- | --- |
| 1-29, AutoStep | 0.4s, 3 reps | 1 of 4 reps finished, see above |
| 1-29, full solve, first + unique | 100-200ms, 3 reps | 5000ms |
| 1-29 with 4 clues removed, full solve | 700 + 400ms, not unique | 2100 + 300ms, not unique |
| 1-29 with no clues, setup pass | about 130ms, removes nothing | |

Its setup pass on the shipped board is about 140 ms: 676 trials, 297 removals, 81 of
81 cells solved, and the grid matches `gen.json`. AutoStep then shows only naked
singles; its log on this board already said little more than that the component ruled
candidates out, so nothing useful is lost.

The 5000ms above is one fixed search order, non-deterministic solve off. With it on,
the app's default, 20 reps each on the shipped board, recorded app, 2026-11-03:
3.9-42.3 s, median 19.5 s, without the prototype, and 100ms on all 20 with it. All
40 read unique. So the gain is not that one order being unlucky.

Why it is faster, as far as it is measured. The full solve makes about 162,800
`update` calls and the pass 1,657, so the gain is fewer calls; a call in the pass
costs more (about 0.08 ms against 0.015). A removal in the pass holds for the whole
solve, and a removal under a guess is undone on backing out. That those extra calls
are mostly repeats is inferred, not counted. Digit order is not the reason: testing
small digits first takes 656 trials and 1,646 calls, against 676 and 1,657 for large
digits first, and the search already tries small digits first (`listDigitsInMask`).

Where the prototype is worse. Every committed 9x9 board but the frozen `-rung1` and
`-base` ones, 22 boards, caps 9 and 12, one rep, a 100 ms timer: none slower. Fifteen
tie and seven gain, the most `cap9-seed10`, 1600ms to 100ms. `cap12-seed11` is the only
one the pass does not finish, 49 of 81 cells, 155 ms in the pass and 200ms either way.
Empty boards at 1-29, the only boards found that are worse, none of them a puzzle:

| empty board | no pass | pass | pass stopping after 100 dry tests |
| --- | --- | --- | --- |
| 9x9 | 400ms | 500ms | 400ms |
| 12x12 | 400ms | 700ms | 500ms |
| 15x15 | 500ms | 1000ms | 400ms |
| 18x18 | 500ms | 1600ms | 500ms |
| 21x21 | 600ms | 2700ms | 600ms |
| 25x25 | 600ms | 4400ms | 700ms |

A big sparse unique board was not reached. `generate.py sample` at 15x15 with cap 29
ran 7 minutes without a grid (stopped), and at 21x21 with cap 21 timed out at 600 s. A
15x15 grid thinned to 124 clues, 15 minutes, is 0ms both ways.

Stopping early. Longest run of trials removing nothing: at most 75 on the 20 of these
boards where the pass ran trials and finished, 41 on the shipped board, 235 on
`cap12-seed11`, every trial on an empty board. Large digits first and small digits
first have no clear winner. With a limit of 100, one rep, those boards keep their
trials, removals and cells exactly, and `cap12-seed11` stops at 484 trials and 48 cells,
76 ms in the pass, 300ms. The limit comes from 9x9 boards, so it may need to grow with
the board. These are scratch tests.

**Timing a frozen fixture now.** The committed `timing-fixture-*.txt` links
embed the square-only `main.js` from before #867, which hands the component no
width or height, so `just time fillomino --board <fixture>` refuses them (the
refusal is quoted under *Readable for sharing* below). To time one, rebuild its
board and givens in `.scratch/` with today's `main.js` and run `just time-link`
on the rebuilt links, the frozen component against the candidate, as the #870
rows below were.

### Candidate reads on bitmasks (#453)

The walk, the seal, the cut block and the doors read `getCandidatesBitMask` and
test the digit's bit, where they built a DigitSet per neighbour with
`getCandidates(c).has(d)`. The door list dedupes on a stamped mask, not a linear
`includes`, and the force, cut and one-door yields pass a cached raw mask. The
`allowed` row is gone: `cutFilter`'s dominator BFS reads allowedness off the
live candidate mask (`cellAllows`), and its parent scan drops the check the
distance test already implies.
Behaviour unchanged: update-strength floor 0 weaker cells, soundness harness 0
violations. `just time fillomino`, 3 reps, non-deterministic solve off:

| 2026-09-18 | v2026.08.14-d47fc4b | fillomino | 5300ms | 4200ms | 0.79 | PASS |
| 2026-09-18 | v2026.08.14-d47fc4b | fillomino after-logical | 0ms | 0ms | — | NO TIME |

two-row rule: SHIP (cold 0.79; after-logical 0 ms on both sides places no constraint).
The after-logical row is structurally unmeasurable on this board, so the cold row is the whole measurement.

### Cell ids coerced with `| 0` (#450)

The main now coerces every cell id (gotcha 10). Regenerating the link left `just time`
with no candidate to build (it refuses a baseline that matches no file), so this is
the link-vs-link comparison, not a `just time` row: the pre-change committed link
(`origin/main`) against the coerced one, both stripped, one rep per variant per
round, 5 rounds, non-deterministic solve off, cold. After-logical is 0ms on both.

| 2026-09-18 | v2026.08.14-d47fc4b | fillomino (link vs link) | 5500ms | 5400ms | 0.98 | interleaved, 5 rounds |

The coercion is neutral on this board, not a measured win.

### The rule seam (#361)

| 2026-09-16 | v2026.08.14-d47fc4b | fillomino | 6100ms | 6200ms | 1.02 | FAIL |
| 2026-09-16 | v2026.08.14-d47fc4b | fillomino after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP

`just time fillomino`, 3 reps per arm, non-deterministic solve off. The
candidate splits `update` into named rule generators and scans once for cut
starve instead of twice; it adds no deduction (the strength test's output is
byte-identical), so the `NO SHIP` line reads the 0.9x deduction rule. The bar
it answers to is the gate-change bar, 1.1x or under on both rows
(`../../docs/real-app-timing.md`), and it clears it: the after-logical row is
0ms on both sides and places no constraint.

The app opens `PUZZLE_LINK.txt` and reaches a verdict on it: **unique**.

| Date | App version | Board | Cold (median of 3) | After logical (median of 3) |
| --- | --- | --- | --- | --- |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9, digits 1-9, 28 givens) | **7700 ms** | 0 ms |

**How this board was found (#310).** A blind 18-seed live-app strip under
this shipped component, a 300-board offline hunt across both digit ranges
(#317's scorer, CP-SAT-sampled and offline-stripped), and an offline
hill-climb of the two live-stripped outliers — full record in `PROGRESS.md`.
The live strip's own harder boards beat everything the offline hunt or the
climb found; two cap12 finalists from the offline hunt timed out live and
were dropped (a timeout is never a verdict). The shipped board is the one
that beat its closest rival (6600 ms) in a live 3-rep timing, out of the two
boards the app still closes fastest among the hardest the hunt found.

Everything below this point predates the shipped instance and ranks the
**component's rungs against each other and against the vendored baseline**,
not this specific board — it is timed on the frozen fixture set instead
(#307, 19 boards, 28-35 givens, each proved unique;
`docs/research/fillomino-baseline/README.md`). Each board there is the
fixture link with one component swapped in, so both sides solve the same
grid.

### Which table is the record

Two tables answer two questions.

**Against the vendored baseline** — the #303 headline — is the first table
below: the shipped component next to the catalog's, on the 8 fixtures the
baseline was ever timed on at this app version. Every number in it is reused,
and each names the sweep it came from.

**Against the rung under it** — the pay-for-itself gate, and the
strength/speed record for the ladder itself — is the rung 3 vs rung 2.5 table
after it: all 19 frozen fixtures, on the code in the tree. Every row
in it is **#309's original sweep, reused as-is** — the component has not
changed since that sweep ran, so #310 added no fresh rows here (per
`docs/real-app-timing.md`, a row is only re-timed when the code it measures
changed). The single **fresh** row #310 adds is the shipped-instance row at
the top of this section (7700 ms / 0 ms, 9x9 digits 1-9, 28 givens) — a
different board from any of the 19 frozen fixtures, timed for the first time
this ticket. The tables under the rung 3 table are further history — #312's
7-board panel and #308's two passes time rung 2.5 and rung 2 against what
came before them, not the shipped code.

### Rung 3 against the vendored baseline — the headline comparison

Baseline column: the community catalog's fillomino constraint, timed log-free
(`docs/research/fillomino-baseline/`). Candidate column: rung 3, the shipped
component. **8 fixtures, 8 SHIP.**

Every number here is **reused, not re-timed**, and each names the sweep it came
from: the baseline column is #308's interim baseline sweep (the `-base.txt`
fixtures) and the rung 3 column is #309's sweep (the `-rung25.txt` fixtures).
That reuse is legitimate on three counts — the two sweeps ran on the same day
against the same app version (2026-09-03, v2026.08.14-d47fc4b); `-base`,
`-rung1` and `-rung25` for one seed are *byte-identical boards* with one
component swapped in, asserted by decoding the 9 seeds that carry a baseline
fixture (cap12 seeds 3, 10, 11, 13, 14, 16, 17, 18, 20) — the same 9 whose
`-rung1`/`-rung25` rows this table reuses; and neither
component has changed since its sweep ran, which is the condition
`docs/real-app-timing.md` puts on reusing a row.

Cold time over the eight falls from **189.4 s to 1.7 s (0.009x)**, and the
median fixture's cold row is **0.004x**. Six of the eight now read 0 ms or
100 ms — the app's own timer resolution.

| Date | App version | Board (one grid, two components) | Baseline (#308 sweep) | Rung 3 (#309 sweep) | Ratio | Row |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed10) | 24500ms | 100ms | 0.004 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed10) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed11) | 24400ms | 1000ms | 0.041 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed11) after-logical | 21900ms | 700ms | 0.032 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed13) | 17800ms | 100ms | 0.006 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed13) after-logical | 800ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed14) | 24200ms | 100ms | 0.004 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed14) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed16) | 21400ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed16) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed17) | 23800ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed17) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed18) | 25500ms | 400ms | 0.016 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed18) after-logical | 23800ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed20) | 27800ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (9x9-cap12-seed20) after-logical | 0ms | 0ms | — | NO TIME |

**Eleven fixtures are untimed against the baseline at this app version** — the
same eleven #308's own table names: cap9-seed1, cap9-seed3, cap9-seed5,
cap9-seed10, cap9-seed18, cap9-seed20, cap12-seed3, cap12-seed4, cap12-seed5,
cap12-seed8 and cap12-seed9. cap12-seed3 does carry a `-base` fixture (one of
the 9 above), but its row was never taken at this app version, so it stays
on the untimed list with the other ten. The pre-bitmask code cleared all 19
against this baseline; that table is in this file's history at `8acf3d7`. Rung 3 beats
rung 2.5 on all 19 (below) and rung 2.5 traces back to rung 2, so nothing here
suggests the eleven would read differently — but they are not measured against
the baseline at this version, and this table does not claim them.

### Rung 3 against rung 2.5 — the pay-for-itself gate

Baseline column: rung 2.5 (#312). Candidate column: rung 3, cut starve behind
the dominator filter. **19 fixtures, 18 SHIP.**

Read across the set: cold time over all 19 falls from **74.0 s to 6.1 s
(0.08x)**, and the median fixture's cold row is **0.04x**. Twelve boards drop to
0 ms or 100 ms — the app's logic pass now finishes them, search and all. The
board rung 2.5 could never ship, cap12-seed14 (1.84x against rung 1, and 1.18x
even with the component bound deleted outright), goes 6700 ms to 100 ms, and
the app still reads `unique` on it.

| Date | App version | Board | Baseline | Candidate | Ratio | Row |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed10-rung25.txt) | 3800ms | 100ms | 0.03 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed10-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed11-rung25.txt) | 4200ms | 1000ms | 0.24 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed11-rung25.txt) after-logical | 3800ms | 700ms | 0.18 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed13-rung25.txt) | 2600ms | 100ms | 0.04 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed13-rung25.txt) after-logical | 300ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed14-rung25.txt) | 6700ms | 100ms | 0.01 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed14-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed16-rung25.txt) | 1100ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed16-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed17-rung25.txt) | 5400ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed17-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed18-rung25.txt) | 6200ms | 400ms | 0.06 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed18-rung25.txt) after-logical | 6200ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed20-rung25.txt) | 5000ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed20-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed3-rung25.txt) | 2300ms | 100ms | 0.04 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed3-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed4-rung25.txt) | 6300ms | 100ms | 0.02 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed4-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed5-rung25.txt) | 3500ms | 300ms | 0.09 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed5-rung25.txt) after-logical | 6100ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed8-rung25.txt) | 4800ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed8-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed9-rung25.txt) | 4900ms | 100ms | 0.02 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed9-rung25.txt) after-logical | 4900ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed1-rung25.txt) | 1800ms | 500ms | 0.28 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed1-rung25.txt) after-logical | 2300ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed10-rung25.txt) | 3200ms | 1800ms | 0.56 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed10-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed18-rung25.txt) | 7100ms | 100ms | 0.01 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed18-rung25.txt) after-logical | 4400ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed20-rung25.txt) | 2400ms | 200ms | 0.08 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed20-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed3-rung25.txt) | 2600ms | 1000ms | 0.38 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed3-rung25.txt) after-logical | 4000ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed5-rung25.txt) | 100ms | 100ms | 1.00 | FLOOR |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed5-rung25.txt) after-logical | 0ms | 0ms | — | NO TIME |

**cap9-seed5 is a measurement-floor row, not a failure.** Rung 2.5 already
finishes that board in 100 ms and its after-logical row is 0 ms on both sides,
so there is no time left on it to win: rung 3 reads the same 100 ms, 1.00x. It
cannot reach 0.9x for the same reason `docs/real-app-timing.md` exempts a gate
change — "unchanged is the pass" (#197). The first sweep read 200 ms there, one
tick of the app's 100 ms readout; two re-runs both read 100 ms, and the row
above is the re-run.

### Rung 2.5 against rung 1 — the #312 panel

Baseline column: rung 1 (#305). Candidate column: rung 2.5, dirty components.
The panel is the three worst rung-2 losses, the two biggest rung-2 wins, and
the two slowest boards of the original five-fixture freeze. **7 boards, 3
SHIP.**

| Date | App version | Board | Baseline | Candidate | Ratio | Row |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed14-rung1.txt) | 3700ms | 6800ms | 1.84 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed14-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed4-rung1.txt) | 4300ms | 6100ms | 1.42 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed4-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed3-rung1.txt) | 2300ms | 2500ms | 1.09 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed3-rung1.txt) after-logical | 3500ms | 3600ms | 1.03 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed5-rung1.txt) | 5200ms | 100ms | 0.02 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed5-rung1.txt) after-logical | 1300ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed16-rung1.txt) | 2700ms | 1100ms | 0.41 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed16-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed8-rung1.txt) | 3800ms | 4400ms | 1.16 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed8-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed5-rung1.txt) | 6200ms | 3400ms | 0.55 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed5-rung1.txt) after-logical | 6400ms | 6200ms | 0.97 | FAIL |

**Every loss shrank; none flipped.** Against the same boards under rung 2
(#308's rows below), cold: cap12-seed14 2.09× → 1.84×, cap12-seed4 1.64× →
1.42×, cap9-seed3 1.35× → 1.09× and its after-logical row 1.29× → 1.03×,
cap12-seed8 1.24× → 1.16×. cap9-seed3 crosses out of a real regression and
into the band where three reps cannot separate one from noise. The wins hold
(0.02×, 0.41×, 0.55×). The SHIP count does not move: the same three ship.

**#312's target was all seven, and it is out of reach from the bound.** The
ticket's fourth optimization — a bitboard flood — was not built, because the
board that decides it was measured with the bound **removed entirely**:
cap12-seed14 still reads **1.18× cold**, over the 1.1× bar. Deleting the rule
outright does not ship that board, so no way of making the rule cheaper can.
What is left to attack is the island-indexed merge rules, which #308 measured
at 1.74–1.79× rung 1 on their own and proved cannot be dropped without going
weaker than the vendored baseline. That is a rung-3 question about their
scope, not a bound-cost question.

### The #308 tables — rung 2 as it shipped at `ac20771`

### Rung 2 against the vendored baseline — interim, 8 of 19 timed

Baseline column: the community catalog's fillomino constraint. Candidate
column: this component. **8 fixtures timed, 8 SHIP** — cold time over the eight
falls from 189.4 s to 36.6 s (**0.19x**), the median fixture cold row 0.19x.
The eleven untimed fixtures are cap9-seed1, cap9-seed3, cap9-seed5, cap9-seed10,
cap9-seed18, cap9-seed20, cap12-seed3, cap12-seed4, cap12-seed5, cap12-seed8 and
cap12-seed9; the pre-bitmask code cleared all 19 against this baseline, and that
table is in this file's history at 8acf3d7.

| Date | App version | Board | Baseline | Candidate | Ratio | Row |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed10-base.txt) | 24500ms | 4200ms | 0.17 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed10-base.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed11-base.txt) | 24400ms | 4500ms | 0.18 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed11-base.txt) after-logical | 21900ms | 3900ms | 0.18 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed13-base.txt) | 17800ms | 2800ms | 0.16 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed13-base.txt) after-logical | 800ms | 300ms | 0.38 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed14-base.txt) | 24200ms | 6900ms | 0.29 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed14-base.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed16-base.txt) | 21400ms | 1100ms | 0.05 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed16-base.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed17-base.txt) | 23800ms | 5500ms | 0.23 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed17-base.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed18-base.txt) | 25500ms | 6200ms | 0.24 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed18-base.txt) after-logical | 23800ms | 6200ms | 0.26 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed20-base.txt) | 27800ms | 5400ms | 0.19 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed20-base.txt) after-logical | 0ms | 0ms | — | NO TIME |

### Rung 2 against rung 1 — the pay-for-itself gate

Baseline column: rung 1 (#305). Candidate column: rung 2 as shipped, bitmask
read included. **19 fixtures, 9 SHIP, 10 do not.**

| Date | App version | Board | Baseline | Candidate | Ratio | Row |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed1-rung1.txt) | 3700ms | 1800ms | 0.49 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed1-rung1.txt) after-logical | 2000ms | 2300ms | 1.15 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed3-rung1.txt) | 2000ms | 2700ms | 1.35 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed3-rung1.txt) after-logical | 3100ms | 4000ms | 1.29 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed5-rung1.txt) | 5200ms | 200ms | 0.04 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed5-rung1.txt) after-logical | 1300ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed10-rung1.txt) | 6800ms | 3600ms | 0.53 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed10-rung1.txt) after-logical | 100ms | 0ms | 0.00 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed18-rung1.txt) | 6700ms | 7300ms | 1.09 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed18-rung1.txt) after-logical | 4000ms | 4400ms | 1.10 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed20-rung1.txt) | 4700ms | 2400ms | 0.51 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap9-seed20-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed3-rung1.txt) | 6200ms | 2300ms | 0.37 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed3-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed4-rung1.txt) | 3600ms | 5900ms | 1.64 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed4-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed5-rung1.txt) | 5500ms | 3500ms | 0.64 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed5-rung1.txt) after-logical | 5800ms | 5900ms | 1.02 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed8-rung1.txt) | 3400ms | 4200ms | 1.24 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed8-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed9-rung1.txt) | 8400ms | 4900ms | 0.58 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed9-rung1.txt) after-logical | 8400ms | 4800ms | 0.57 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed10-rung1.txt) | 8500ms | 4000ms | 0.47 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed10-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed11-rung1.txt) | 4300ms | 4200ms | 0.98 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed11-rung1.txt) after-logical | 3700ms | 3700ms | 1.00 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed13-rung1.txt) | 3700ms | 2600ms | 0.70 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed13-rung1.txt) after-logical | 200ms | 300ms | 1.50 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed14-rung1.txt) | 3300ms | 6900ms | 2.09 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed14-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed16-rung1.txt) | 2500ms | 1100ms | 0.44 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed16-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed17-rung1.txt) | 4900ms | 5300ms | 1.08 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed17-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed18-rung1.txt) | 5900ms | 6100ms | 1.03 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed18-rung1.txt) after-logical | 5900ms | 5900ms | 1.00 | FAIL |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed20-rung1.txt) | 7100ms | 5100ms | 0.72 | PASS |
| 2026-09-03 | v2026.08.14-d47fc4b | fillomino (timing-fixture-9x9-cap12-seed20-rung1.txt) after-logical | 0ms | 0ms | — | NO TIME |

**The gate is mixed, and the record says so.** The ten that do not ship are
cap9-seed1, cap9-seed3, cap9-seed18, cap12-seed4, cap12-seed8, cap12-seed11,
cap12-seed13, cap12-seed14, cap12-seed17 and cap12-seed18.

Read across the set rather than per board, rung 2 wins: cold time over all 19
fixtures falls from 96.4 s to 74.1 s (**0.77x**), and the median fixture's cold
row is **0.70x**. The wins are large (0.04x, 0.37x, 0.44x, 0.47x) and most of
the ten are not losses on the clock at all. Four sit between 0.98x and 1.09x on
their cold row — cap12-seed11, cap12-seed18, cap12-seed17 and cap9-seed18 —
inside the band where three reps on a board this slow cannot separate a
regression from noise. Two more win clearly on cold and fail only on an
after-logical row: cap9-seed1 at 0.49x cold, 1.15x after logical, and
cap12-seed13 at 0.70x cold, 1.50x on an after-logical row that reads 200 ms
against 300 ms. Four are real: cap12-seed14 at 2.09x, cap12-seed4 at 1.64x,
cap9-seed3 at 1.35x and cap12-seed8 at 1.24x.

The cost that shows up in those three is the component bound. Every other rule
is bounded by the digit — a walk stops at `k + 1` cells. The bound is bounded by
the **board**: one flood per digit over all 81 cells, on every call. That is why
the losses cluster on the digits-1-12 range, which pays it twelve times per call
instead of nine. The ablation above is why it ships anyway: the bound is where
every one of rung 2's extra deductions comes from, and no cheaper version of it
survived measurement. Making that flood cheaper without changing what it deduces
is #312.

No rung is ever weaker than the one under it. On this example's strength fuzz
the shipped component removes 23432 candidates the vendored baseline keeps over
600 states — against rung 2's 21084 and rung 1's 7352 — and 0 that the baseline
removes and it keeps. Against rung 2 itself, over the fixpoint floor's 200
states, cut starve removes 856 candidates rung 2 settles on and gives none
back.

## Neighbour helper takes width and height (#866)

The shared neighbour helper (`_shared/dominator.js`) takes the board's width
and height, so the shipped link's embedded code changed with no deduction
added or removed: the bar is 1.1x or under on both rows. The controller's
quiet-box re-run, `just time fillomino`, 3 reps, non-deterministic solve off:

| date | app version | fixture | baseline | candidate | ratio | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-10-22 | v2026.10.05-a3aef4c | fillomino | 4800ms | 4600ms | 0.96 | — |
| 2026-10-22 | v2026.10.05-a3aef4c | fillomino after-logical | 0ms | 0ms | — | — |

## Any width and height (#867)

`main.js` reads the board's width and height, so the shipped link's embedded
code changed while the component did not. This row is `just time-link` of the
committed link before the change against after it, not a `just time` row (no
component changed, so `just time` has no candidate to build):

| Date | App version | Board | Before | After | Ratio | Row |
|---|---|---|---|---|---|---|
| 2026-10-22 | v2026.10.05-a3aef4c | fillomino cold | 4500ms | 4400ms | 0.98 | — |
| 2026-10-22 | v2026.10.05-a3aef4c | fillomino after-logical | 0ms | 0ms | — | — |

The soundness harness, the update-strength gate and the rung-2 fixpoint floor
(`ac20771`, handed the board's neighbour lists) also run on a 7 wide, 5 high
fixture (zero violations, zero weaker cells), and `pipeline.test.py` carries
the same board as `gen_15g.json` / `PUZZLE_LINK_15g.txt`. A board that is not
square ships `minDigit` and `maxDigit`, so that link offers 1-7 in the app: the
digits its rules text names and its proof ran on (`pipeline.test.py` asserts
the three agree).

Tag 03 (CJK, 14 x 15, Logic Masters 00054B) timed out at 1200 s on the repo
model at digits 1..9 and at 1..15: no verdict for either
(`docs/research/fillomino-tag03-verdict.md`).

## Readable for sharing (#870)

The component and the two files it includes (`_shared/dominator.js`,
`_shared/stamp.js`) were rewritten for a setter who reads some JavaScript: the
rules in puzzle words, **island** and **region** defined once, each rule's code
under the comment that explains it, and new names (*What the component
deduces* uses them). The deductions did not change.
`equivalence.test.mjs` holds the rewrite to a frozen copy of the component as
it stood before (`.golden/FillominoComponent.95bf886.js`, includes spliced in).
It runs a search on each of the 19 frozen fixtures and fuzzes states around a
solution and away from one, and it requires the same removals, cell by cell and
in the same order, on every call. Each call runs twice, once with removals
applied as made and once with them held to the end of the call. The committed
links were rebuilt, and `PUZZLE_LINK_annotated.txt` is the shipped board with
the comments kept.

No deduction was added or removed, so the bar is 1.1x or under on both rows,
3 reps, non-deterministic solve off, interleaved.

`just time fillomino`, the shipped board:

| date | app version | fixture | baseline | candidate | ratio | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-10-22 | v2026.10.05-a3aef4c | fillomino | 4300ms | 4500ms | 1.05 | FAIL |
| 2026-10-22 | v2026.10.05-a3aef4c | fillomino after-logical | 0ms | 0ms | — | NO TIME |

`FAIL` and `NO SHIP` read the 0.9x deduction rule. The gate-change bar holds:
1.05x cold, and 0 ms on both sides after the logic pass.

**The two fast paths, measured.** The rewrite was written plain first. Two
fast paths stay, each behind a helper named for what it answers, because the
plain version misses the bar on the shipped board. Each row is the rewrite with
only that helper made plain, against the committed link:

| Variant | Cold | After logical | Verdict |
| --- | --- | --- | --- |
| `hasCandidate` reads `getCandidates(cell).has(digit)` instead of the candidate bitmask | 4300ms → 4900ms, 1.14x | 0ms / 0ms | misses 1.1x; the bitmask read stays |
| no `cellsRegionCanSkip` shortcut: rule 4 re-searches every empty cell of the room | 4400ms → 4900ms, 1.11x | 0ms / 0ms | misses 1.1x; the shortcut stays |

**The three slowest frozen rung-25 fixtures.** `just time fillomino --board
timing-fixture-9x9-cap9-seed10-rung25.txt` refuses:

```
ValueError: fillomino: no backend file (main.js, main-global.js, house-gac.js) matches the committed 'Fillomino' backend; the likeliest cause is an uncommitted fillomino/PUZZLE_LINK*.txt rebuilt against edited code -- the baseline it used to be no longer exists in this tree
```

The fixtures still embed the square-only `main.js` from before #867, which
hands the component no width or height, so today's component cannot run inside
them as committed. Each row below is `just time-link` (link against link,
interleaved) of the fixture's board and givens rebuilt with today's `main.js`:
the frozen component (a) against the rewrite (b). The rebuilt links were built
in `.scratch/` and are not committed. "Slowest" is by rung 3's cold row in the
rung 3 against rung 2.5 table above: cap9-seed10 (1800 ms), cap12-seed11
(1000 ms) and cap9-seed3 (1000 ms).

| Date | App version | Fixture | Before (a) | After (b) | Ratio |
| --- | --- | --- | --- | --- | --- |
| 2026-10-22 | v2026.10.05-a3aef4c | cap9-seed10 cold | 1700ms | 1700ms | 1.00 |
| 2026-10-22 | v2026.10.05-a3aef4c | cap9-seed10 after-logical | 0ms | 0ms | — |
| 2026-10-22 | v2026.10.05-a3aef4c | cap12-seed11 cold | 900ms | 900ms | 1.00 |
| 2026-10-22 | v2026.10.05-a3aef4c | cap12-seed11 after-logical | 700ms | 700ms | 1.00 |
| 2026-10-22 | v2026.10.05-a3aef4c | cap9-seed3 cold | 800ms | 800ms | 1.00 |
| 2026-10-22 | v2026.10.05-a3aef4c | cap9-seed3 after-logical | 0ms | 0ms | — |

**Sanity boards, not the bar.** Two published puzzles, each built from
`.scratch/` with today's `main.js`, digits 1-9, frozen component (a) against
the rewrite (b), `just time-link`. Neither board nor any link built from it is
committed.

- "Squeeze Play" by Thomas Snyder, gmpuzzles.com/s/130309Sque, CC BY-NC-ND 3.0.
  10x10, 34 givens.
- "Tag 03 - Fillomino" by CJK, Logic Masters Deutschland puzzle 00054B. 14x15,
  56 givens.

| Date | App version | Board | Before (a) | After (b) | Ratio |
| --- | --- | --- | --- | --- | --- |
| 2026-10-22 | v2026.10.05-a3aef4c | Squeeze Play cold | 100ms | 100ms | 1.00 |
| 2026-10-22 | v2026.10.05-a3aef4c | Squeeze Play after-logical | 0ms | 0ms | — |

Tag 03 has no row. The driver refused on the frozen component's cold reps:

```
time-link: app-solve.mjs: .../tag-b.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

That is the recorded outcome; no other protocol was tried. The board is not
proven unique on the repo model either (`docs/research/fillomino-tag03-verdict.md`).
