# Example layout

Every example lives in its own dir under `examples/` (`_shared/` is not an
example). `examples/_shared/check_layout.py` walks `examples/*/`, skips
`_shared`, and checks every example against this page. `just check` runs it,
so a missing required file or a bad link name fails the gate.

## Required files

| File | Holds |
| --- | --- |
| `example.toml` | The example's traits, read by `check_layout.py` and `just time` (see [The manifest](#the-manifest)) |
| `README.md` | What the example builds, how to regenerate it, the `## Timing` row |
| `main.js` | The SudokuMaker constraint definition for the **local** link (paste target); registers the line component per drawn group |
| `main-global.js` | The definition for the **global** link (paste target); builds frame lines from the grid, registers the line component plus the global-only components. Never reads `input.groups` (#194). It does not build the frame itself: it splices in the one shared reader (below) |
| `*Component.js` (at least one) | The pasted constraint snippet(s). One example, `house-gac`, ships none of its own: its one component lives in `examples/_shared/` on purpose, shared with every other board that registers the same filter, and its `example.toml`'s `shared_component` names it there instead of demanding a local copy that could drift |
| `build_link.py` | Builds `PUZZLE_LINK.txt` (and variants) from a generated board |
| `build_link.test.py` | Tests `build_link.py` |
| `BUILD` | Wires the example's suites into Pants: one `unit(...)` call listing each test file and the harness; `gate.test.py` fails on a test file the call does not name (see `docs/pants.md`) |
| `soundness-harness.mjs` | The soundness fuzz — zero removed true candidates |
| `update-strength.test.mjs` | Never-weaker fuzz through `harness-lib.strengthSweep`; the floor is a frozen copy under `.golden/`, named `<stem>.<commit>.js` for the commit it came from, or `<stem>.floor.js` when the floor landed in the same squash-merged PR as the component (up-to-n's) |
| `OPTIMIZATION_LOG.md` | Table of speed attempts, kept or rejected, with why |
| `PUZZLE_LINK.txt` | The shipped board — the one link a reader opens |
| `PUZZLE_LINK_local.txt` | The local-lane board |
| `gen_local.json` | The board data behind `PUZZLE_LINK_local.txt` |

`main-global.js`, `PUZZLE_LINK_local.txt` and `gen_local.json` are required on
every example except one with no local/global duality: it ships `main.js`
alone. The reason is either a whole-grid or fixed-geometry constraint with no
drawn groups to split a local lane from, or groups drawn but no global lane,
the clues being typed into them. Each such example's manifest says
`lanes = "single"`, and `check_layout.py` reads it. A ring board that ships
its global lane and no local one ships `main-global.js` in `main.js`'s place
and says `lanes = "global"`.

## The manifest

Each example states what is special about it in an `example.toml` beside its
code, and `check_layout.py` and `just time` read it, so neither names an
example. `examples/_shared/manifest.py` loads and validates it: an unknown key
or a bad value fails, and `check_layout.py` reports a missing manifest as a
violation.

| Key | Meaning | Default |
| --- | --- | --- |
| `timed_component` | The registered component `just time` follows (`--component` overrides it for one run). Required | — |
| `constraint_name` | The constraint's name on its board, for a builder that reads it | none |
| `lanes` | `"split"` (local and global lane), `"single"` (`main.js` alone; the case for a whole-grid or fixed-geometry constraint, or one whose clues are typed into its groups) or `"global"` (`main-global.js` alone; a ring board that ships no local lane, isofill-skyscraper's) | `"split"` |
| `rules_prefix` | What the link's rules text opens on: `"inner-grid"`, `"ringless"` (a plain board with no clue ring) or `"none"` (not sudoku) | `"inner-grid"` |
| `houses` | `false` for a bare board with no row, column or box rule | `true` |
| `digits_exceed_lines` | `true` where the digit range is deliberately wider than the interior lines | `false` |
| `shared_component` | A component whose one file lives in `examples/_shared/` | none |
| `generator_less_links` | Links with no `gen*.json` behind them | `[]` |
| `annotated_keeps_comments` | `true` where the example's `_annotated` link embeds the shared component through the comment-keeping minify, so `check_stale_backend_code` compares it against that copy (`house-gac`) | `false` |
| `rowcol_backend` | The name a borrowed, non-frame rows-and-columns backend ships under | none |
| `boardless` | `true` for an example that holds components and the harness that checks them and ships no board of its own: it needs only `README.md`, a `*Component.js` and `soundness-harness.mjs` (`count-digits-gac`) | `false` |
| `houses_only` | `true` for a board whose backend registers only built-in `HouseComponent`s: no component of its own, so no `*Component.js`, `soundness-harness.mjs`, `update-strength.test.mjs` or `OPTIMIZATION_LOG.md`. It needs `README.md`, `main.js`, `build_link.py`, `build_link.test.py`, `PUZZLE_LINK.txt` and `forced_houses.test.py`, one CP-SAT test proving no two cells of any registered house can be equal. `just time` then reports baseline rows only (`squishdoku`) | `false` |

`rules_prefix = "none"` and `houses = false` stay two separate fields: each is
its own question, and a new non-sudoku example argues both (2026-09-07 ruling).
A new example writes its manifest first; the checker has nothing to guess from.

## Which lane a link runs (#268)

Every split example says the same thing by the same file names:

- **`PUZZLE_LINK.txt` runs the global lane** — `main-global.js`, no drawn
  groups, the backend builds the lines itself. It is the board a reader opens
  and the board the gate timing row is measured on.
- **`PUZZLE_LINK_local.txt` runs the local lane** — `main.js`, one drawn group
  per line, recorded in `gen_local.json`.

There is no `global` tag: the bare name already means the global lane, so a
`PUZZLE_LINK_global.txt` names nothing and `check_layout.py` rejects it.

Which lines the local board draws is the example's own call. A rule that holds
on any line ships **bent paths**, so the bare-line rules have a board to play
(`build_size.py --paths`). A rule that needs a straight line — outside-sudoku's
window is a box extent along the line's direction, and a bent path has no
direction — ships the frame lines drawn instead, and its README says why.

## One rule, one example

A rule gets one example directory, with the local and global variants above.
A second directory for the same rule drifts from the first: `numbered-rooms`
and `numbered-rooms-lines` grew two components for one rule, and only one of
them was sound on a drawn line. `check_layout.py` holds the folded-away names
in `retired-examples.toml` and fails if such a directory comes back (#238).

## Optional files

Run when present, skipped when absent:

| File | Notes |
| --- | --- |
| `.golden/` | Regression goldens for the recovery/speed probes, and the strength tests' frozen floors |
| `recovery-probe.mjs` (+ test) | Recovery probe and its test |
| `main-chosen.js` | The **chosen** lane's paste target: one drawn group of ring cells, each a frame clue (`docs/line-contract.md`, "The chosen lane"). The combiner (`tools/combiner/`) ships it when two or more outside-clue constraints share a ring; no link does |
| `main-global-one-sided.js` | skyscraper's `main-global.js` for a frame whose lines are not all 1 to their own length (a grid that is not square, or a wider digit range): the two-clue component checks nothing there. The combiner (`tools/combiner/`) ships it; no link does |
| `main-chosen-one-sided.js` | The same for skyscraper's `main-chosen.js` |
| `main-ringed.js` | isofill's and fillomino's `main.js` for the grid inside a ring of clue cells: the rule alone, with the outside-clue constraints beside it. The combiner ships it; no link does |
| `build_size.py` | Builds boards at other sizes, and re-encodes a committed one with `--rebuild <n>` — current component code, no fresh CP-SAT search (`lanes.main`) |
| `verify.py` | Uniqueness proof (CP-SAT). Never auto-discovered — wire it in yourself or leave it out: skyscraper's is a few sub-second solves and isofill-skyscraper's one proof of a few seconds (its README has the time), both named in `tests/all.sh`, which `just test` runs, isofill's searches for minutes and waits for `just verify-isofill`, outside-sudoku's is slow and is run by hand from its README |
| any other `*.test.mjs` / `*.test.py` | Picked up by `just test`, no justfile edit needed; it needs its name in the `suites=[...]` of the example's `BUILD`. A test named in a `heavy_*` list in `tests/all.sh` runs under `just test-heavy` instead, so only `check-full` runs it |

## Link grammar

```
PUZZLE_LINK[_<size>][_<givens>g][_<tag>]*.txt
```

- `<size>` is `NxN` (e.g. `6x6`).
- `<givens>g` is a given count, e.g. `30g`.
- `<tag>` is zero or more of `clued`, `original`, `silent`, `local`,
  `annotated`, and present tags must chain in that fixed order —
  `PUZZLE_LINK_clued_original.txt` is valid, `PUZZLE_LINK_original_clued.txt`
  is not.
- Parts join with `_`. No hyphens, no seeds, no other free text.
- A link may sit in a board's own subdirectory (`count-digits-gac/sparse/`,
  `house-gac/base/`); every one is gated: `check_layout` reads every
  committed link under the example, so the name grammar and the share
  criteria reach it (#659). Name it by this grammar inside its own
  directory. The gen/link pairing below is checked at an example's top level
  only. A dot directory is scratch and is not read.
- A link file holds one URL and nothing else. Seed, date, and solve time go
  in the README or `OPTIMIZATION_LOG.md`, not the filename.

Examples: `PUZZLE_LINK.txt`, `PUZZLE_LINK_6x6.txt`, `PUZZLE_LINK_clued.txt`,
`PUZZLE_LINK_6x6_original.txt`, `PUZZLE_LINK_30g.txt`,
`PUZZLE_LINK_35g_silent.txt`, `PUZZLE_LINK_clued_original.txt`,
`PUZZLE_LINK_local.txt`, `PUZZLE_LINK_annotated.txt`.

`annotated`, like `clued` and `original`, names a hand-built twin of another
committed link's board rather than its own fresh CP-SAT search — see
`NO_GENERATOR_TAGS` in `check_layout.py`. Its embedded code is kept
uncompressed (comments and blank lines in, the lint directive out) for a
reader inside the app's own code box; which examples ship one, and which board
each carries, is `docs/share-checklist.md` § 4.

`PUZZLE_LINK.txt` is the **shipped link** — the one a reader opens. Any other
`PUZZLE_LINK_*.txt` is a **variant link**.

`check_layout.py` decodes every `PUZZLE_LINK*.txt` too (`uv run`; the codec is `sudoku_kit.link_codec`) and
gates the two mechanical
pre-share criteria: the link opens clean (no entered values on non-given
cells — except a `_clued` link, which fills the outside-clue ring on
purpose) and the comment starts with "Normal sudoku rules apply on the
inner grid" — except an example whose manifest says `rules_prefix = "none"`
(isofill and fillomino are not sudoku, and their rules text must not mention
sudoku), and a no-ring board (below) or an example whose manifest says
`rules_prefix = "ringless"`, or a `"sudoku"` document (the app gives it every
row and column and it has no ring), whose comment starts "Normal sudoku rules
apply." instead. See
`docs/share-checklist.md` for the full pre-share list.

The **name** grammar above binds `PUZZLE_LINK*.txt` only, but the share
criteria bind every committed link: a `.txt` beside an example whose text
starts with `https://sudokumaker.app/?puzzle=` is decoded and checked too,
whatever it is called. That covers fillomino's 19 frozen fixture triples and
its hunt records — 50 links that used to sit outside the glob. A `.txt` that
is not a link (a golden, a note) is left alone.

It also checks each link's component set against the code embedded in
that same link: a link ships exactly the components its backend registers,
plus any a shipped component constructs through `customComponents` (a
wrapper that swaps itself out, as `count-digits-gac/required-digits/` does).
The builder asserts this when it writes a link (`lanes.Lane.check`), but a
committed link goes stale on its own — the builder's list changes and the
link is never regenerated (#287, #289, #290, #291). Regenerate the stale
link from its committed `gen_*.json` with the example's
`build_size.py --rebuild <n>`.

The frame's own two shared backends (`_shared/frame-rowcol.js`,
`_shared/frame-corners.js`) go stale the same way. Every framebuilt link
carries a copy of frame-corners, and of frame-rowcol unless its Spec's interior
has no row/column houses (`rowcol_houses=False`, as isofill-skyscraper's): a
real change to either means rebuilding every link that carries it in that
commit. `check_stale_backend_code` compares each embedded copy against the
file in the tree and names the stale one; `check_houses` steps aside for a link
that carries the row/column backend, rather than counting missing rows at it,
and for a `"sudoku"` document, whose rows and columns the app adds itself
(`SudokuRules`, `bundle.claude.js:11450-11456`). A `"custom"` document that
carries the bare `SudokuRules` constraint (type 2003, squishdoku's) gets its
rows and columns the same way, so the check steps aside for it too.
Both backends need this sweep, and `frame-corners.js` needs it most: it
registers a built-in `PredefinedCandidatesComponent`, so its constraint ships no
component file and the component check above has no set to compare it against.

## When a board has to be a `"custom"` document

The outer ring is what needs it. A board with clue cells outside the grid needs
a `"custom"` document: the app validates a sudoku document's regions and sizes,
and a ring is neither. **A plain 9x9 does not need one** (owner ruling,
2026-09-19). Custom constraints and their component code register on a
`"sudoku"` document too -- the solver's handler for them
(`registerConstraintHandler(ConstraintType.Custom, ...)`) has no puzzle-kind
check.

Two things a plain 9x9 pays for choosing `"custom"` anyway:

- **Rows and columns stop being free.** `SudokuRules` is prepended only for
  `spec.type === Sudoku` (`bundle.claude.js:11455`), so the board has to carry
  a row/column backend of its own, plus the manifest's `rowcol_backend`
  exemption below that lets a static decode see through it.
- **The technique set narrows.** A sudoku document gets
  `StandardLogicStepsGenerator`; a custom one gets `CustomLogicStepsGenerator`,
  which filters to `CustomPuzzleEnabledStepTypes`. A timing or AutoStep row
  taken on a custom board is therefore taken against a restricted set of
  techniques, which is worth saying out loud when the row is the evidence.

A **no-ring** board (`no_ring.NoRing`, up-to-n's) is a bare n x n
`"custom"` document with no clue ring, and its shared backend is
`_shared/grid-rowcol.js`, which declares every whole row and column. A link
carrying it is what `link_checks.py` treats as no-ring: `check_stale_backend_code`
checks its copy for staleness and `check_digit_range` its digit range the same way, `check_houses`
steps aside for it, the filled-ring check does not apply (its edge cells are
the puzzle), and its comment opens with the no-ring sentence above. The live
editor opens a `"sudoku"` document as 9x9 whatever its width says, which is
why the header is not used (`docs/research/368-up-to-n-setup-throw.md`).

`check_houses` steps aside the same way for house-gac's board, which carries
docs/research/406-gac-demo's own non-frame "Rows & Columns" backend instead —
it declares its houses in a `postprocessJSON` function too, the same blind
spot a static decode has for the frame's backend. house-gac does not own or
rebuild that backend, so there is no `check_stale_backend_code`-style staleness
check for it; the example's `example.toml` `rowcol_backend` names the one
constraint, scoped to that one example, that `declares_rows_and_columns`
recognizes.

The same check requires a frame link to declare `minDigit`/`maxDigit`. The app
defaults a custom puzzle to 1..9 whatever the grid size (#461), and both
backends read `helpers.digits`: an undeclared range rests on that default. A
range that does not span the interior line makes every row and column silently
degrade from a named `HouseComponent` to a plain `DifferentDigitsComponent`,
and the corner pin lands on the wrong digit, so the check compares `maxDigit - minDigit + 1` against the interior line length
rather than only asking that both fields are there. `hit-counts` is the one
example exempt: it runs `minDigit: 0` so a clue can read 0 and keeps 0 out of
the interior with a look-and-say cage, so its lines are all-different by
design.

A `gen*.json` records the board, not the frame backends' code — those come from
the tree at build time (`document.refresh_frame_backends`), so a copy kept in
a template is dead data that can only drift. `check_gen_frame_backends` requires
the field to be empty.

Every example's `build_link.py` takes `--refresh`, the command a stale-backend
violation names, and it rewrites every committed link of the example that
embeds shared code. `size_builders.test.py` runs it on every example in a copy
of the tree and fails on a link it leaves unwritten or changes. A laned
example ends with `lanes.link_main(SPEC, ...)`: `lanes.rebuild_all` re-encodes
every carved `gen*.json` board against the tree, then each extra step rewrites
the links no gen JSON records. skyscraper's step is
`build_original.build_all`, its four `_original` twins; outside-sudoku's is
`build_clued.build`, its `_clued` twins. Two frame boards have no `gen_*.json`
and so no `--rebuild`: `running-start/PUZZLE_LINK.txt`, rebuilt whole by its
own `build_link.py`, and `numbered-rooms/PUZZLE_LINK.txt`, which is
hand-built; their step is that hand-built rebuild. numbered-rooms' also pins
its digit range and rewrites its rules text — nothing else writes either; both
values belong to that one board. Both go through
`document.refresh_frame_backends`. numbered-rooms has three more hand-built
links derived from `PUZZLE_LINK.txt` (`_original`, `_clued`,
`_clued_original`); its step drives `build_original` and `build_clued` after
the rewrite, so one refresh leaves all four in step. The examples with no lane
give `link_swap.swap_main` a refresh body of their own: dutch-flatmates and
house-gac rebuild every link including the `_annotated` twins, squishdoku both
boards, and count-digits-gac the two `required-digits/` links, the only ones
it ships that embed a shared backend. isofill and fillomino embed no shared
code, and their `--refresh` is `bareboard`'s rebuild of `PUZZLE_LINK.txt`
alone. `--refresh` takes no other flag: it
refuses `--out`, `--board`, `--backend` and an example's own, rather than
ignore them. After such a
rebuild, re-check every link in the live app and record what it said:
`docs/frame-link-verdicts.md` holds that sweep.

## Board naming

- `gen.json` — the shipped board.
- `gen_<token>.json` — a variant board, `<token>` equal to the paired link's
  own suffix (everything after `PUZZLE_LINK`): a size (`gen_6x6.json` pairs
  with `PUZZLE_LINK_6x6.txt`), a givens count (`gen_30g.json` pairs with
  `PUZZLE_LINK_30g.txt`), or a size/givens/tag combination
  (`gen_35g_silent.json` pairs with `PUZZLE_LINK_35g_silent.txt`).
- A generator may keep extra input files; they are inputs, not "the board."
- On the shared interactive-outside frame that pairing is stated once in code:
  each lane's `files(n)` (`lanes.RingGlobal`, `lanes.RingLocal`,
  `no_ring.NoRing`). The 9x9 is plain-named on both
  lanes (`PUZZLE_LINK.txt` / `PUZZLE_LINK_local.txt`), every other size carries
  its `NxN` tag, and an example whose `PUZZLE_LINK.txt` is some other,
  hand-built board says so with `Spec.plain_global_9x9 = False`. A no-ring
  example has only the drawn-groups lane, so its names carry no lane tag: its
  9x9 is `PUZZLE_LINK.txt` and every other size `PUZZLE_LINK_<n>x<n>.txt`. A
  second board of one size takes a size tag on its own and is rebuilt through
  the lane's `rebuild(n, pair=...)` (up-to-n's `PUZZLE_LINK_9x9.txt`).
- The pairing runs both ways where a link is generated: `check_layout.py`
  flags a `gen*.json` with no matching link, and a link with no matching
  `gen*.json`, same as above. Three kinds of link are exempt from needing one
  back: a `_clued`/`_original` twin (`build_clued.py`/`build_original.py`
  re-encode an already-generated board with different wrapper code or extra
  clues, never their own fresh gen JSON), numbered-rooms' hand-made
  `PUZZLE_LINK.txt`, which its own README says no generator produces at all,
  and house-gac's `PUZZLE_LINK.txt`, whose board and givens come from another
  committed link (`examples/house-gac/base/PUZZLE_LINK.txt`),
  re-proved unique with CP-SAT rather than generated from a `gen*.json` this
  example owns. Each example's `example.toml` names its own in
  `generator_less_links`.

## The `original/` baseline

A vendored baseline — code and links a test or `just time` compares
against — lives under an `original/` subdir, which mirrors the example's own
layout for the baseline component. `_original` links pair with it where
`just time` is the comparison; fillomino's `original/` has none, because
`update-strength.test.mjs` is (#659). Keep an `original/` baseline only where a
test or `just time` actually compares against it — not as a general
changelog.

## The shared frame reader, and `#include`

Every `main-global.js` reads the same frame off the board, so it is written
once, in `examples/_shared/frame-lines.js`, and spliced into each paste target
by a directive line:

```
// #include ../_shared/frame-lines.js
```

The included file is a **paste segment**, not a module: plain function
declarations, no `import`/`export`, because the app runs the assembled text as
a bare script. It declares `frameLines(puzzle)` — every clued line as
`{ side, clue, line }`, the line read inward from its clue — and
`framePairs(lines)` — the opposite-end pairs, L with R and T with B, by
construction rather than by a scan for one line that is another reversed.
`framePairs` takes the whole `frameLines` list, in its order, and refuses
anything else: a filtered or odd-length list would otherwise pair two clues on
the same side, or the last entry with `undefined`.

The splice happens wherever the source is turned into something that runs:
`minify_js` / `minify_file` (`examples/_shared/minify.py`) for the link a
builder writes, and `assembleSource` (`examples/_shared/include.mjs`) for the
Node tests, harnesses and probes. A path resolves against the including file's
own directory; a missing file, a cycle, or a directive naming no path stops the
build. A pinned update-strength floor is a frozen copy under the example's
`.golden/`, named `<stem>.<commit>.js` for the commit it was taken from and
written with its includes already spliced in as of that commit, so it loads
as it shipped even after an included file has changed. The suite runs in
Pants's sandbox, which holds no git history, so the floor is a file and not a
`git show`.

Because a paste target's body can arrive through a directive, anything that
judges what a file does reads the ASSEMBLED text, not the raw file:
`check_layout.check_lanes` minifies both paste targets before looking for
`getCellAt(` and `input.groups`, and `time_example.resolve_backend_file` builds
its ground truth from a checkout of git HEAD so an edited include cannot leak
into it.

## Extension rule

- `.js` — a snippet pasted into SudokuMaker. Harnesses and tests load it by
  reading the file and `eval`-ing it; it never runs directly under Node.
- `.mjs` — Node tooling: harnesses, probes, tests.
