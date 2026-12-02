# The line contract

What an outside-clue component may assume about its line, how it learns the
rest from the app, and how the local and global variants of one example, and
its chosen lane, share code. Decided on the map issue #187, ticket #191. Terms are in `GLOSSARY.md`.

## Line kinds

A line is one of two kinds, ordered. A rule that needs one kind also fires on
every kind above it.

| Kind | Digits may | Learned from |
|-|-|-|
| **bare** | repeat, be absent, any length | nothing — the default |
| **house** | not repeat | `!puzzle.getCellsCanHaveRepeats(line)` |

A house also carries one digit-set fact, **`oneToN`**: the union of live
candidates across the line is exactly `{1..line.length}`, so the line is a
permutation of `1..n`. It is a fact beside the kind, not a third kind: the
rules that need a full house need exactly that set, and none reads a full
house of any other set.

"Clued at both ends" is not a kind. It is a **pair** shape, owned by the global
main code (below). The global lane gets those pairs from `framePairs`, which
reads them off the frame's own order — L with R on a row, T with B on a column
— rather than searching for a line that is another line reversed. A frame line
therefore cannot come out unpaired, and the local lane, where an author may
have drawn one end and not the other, is where a lone clue is handled.

## What a component may assume

- Nothing about the line's digits beyond its kind.
- The group order: `cells[0]` is the clue, the rest is the line nearest the
  clue first (gotcha 3).
- The digit range comes from `helpers.digits.minDigit` / `maxDigit`, never
  1–9. `puzzle.spec.digitCount` is the digit count.
- A one-cell line reads as a house (the app says so; no special case).
- A rule that needs the line's digit set to be `{1..n}` (hit-counts n-1,
  side sum) reads `oneToN`; `kind` alone does not promise it.

## How a component gates

Every outside-clue component asks through one snippet,
`examples/_shared/line-kind.js`, spliced in by `// #include
../_shared/line-kind.js`: `lineKind(instance, puzzle, cells)` returns
`{ kind, oneToN }` and follows every rule below. Change the rule there, not in
a component.

- **Ask in `update`, never in main code.** `getCellsCanHaveRepeats` walks the
  exclusion groups registered so far; main code runs at register time and can
  miss the built-in houses, `update` runs at solve time and sees them all
  (gotcha 6, verified #189).
- **Query the line only**, never clue + line: a ring cell in the list flips the
  answer to `true`.
- **Latch the repeats answer both ways; re-read the digit set every call.**
  The re-ask-every-call rule applies to `oneToN` only. Whether a
  line can repeat (bare vs. house) comes from `getCellsCanHaveRepeats`, a
  geometry fact fixed once `update` first runs, so it is cached whether it
  comes back true or false and the O(n) walk runs once per line
  (`component-contract.md`'s never-cache rule is about candidates, not this).
  One caveat: the solver can retire a filled built-in house for the rest of a
  branch, which can only weaken a cached answer, never make a removal unsound.
  `oneToN` is a candidate fact: whether the union of live candidates across
  the line is exactly `{1..line.length}` changes with the search node, so
  `update` re-tests it on every call rather than latching it once reached — latching it is what
  made #336 unsound. (A length test against `digitCount` does not work
  either: hit-counts boards run `minDigit 0` for the clue ring and a cage
  removes 0 from the inner grid during solving, so the line's digit set only
  settles after the first `update`. Decided #193.) The app rebuilds every
  component on every edit, so a redrawn group gets a fresh instance and a
  fresh answer. Never cache in a file-level variable.
- **One component, gated rules.** Each rule starts with its gate
  (`if (instance.kind < HOUSE) …`). No per-kind component files, no
  `replaceComponent` swap.

## Ties

`const ALLOW_TIES = false` at the top of each component file that compares
digits along the line (running-start descent, skyscraper "taller"). Strict is
the default; the author flips the constant in the segment. No author input.
Expect the loose mode to prune less (precedent: ISS `FullRank.TIE_MODE`,
`docs/research/190-one-sided-clues-ties-non-house-lines.md` §7).

The flag says what a tie **means**. The line's kind then says how hard a rule
may **push**: on a house no two cells hold the same digit, so a `<=` a rule
would otherwise have to settle for tightens to `<` whichever way the flag
reads. Take that tightening where the strength matters — running-start gives
up 3.4× on its shipped frame board without it (#239,
`examples/running-start/OPTIMIZATION_LOG.md`) — and ask
`getCellsCanHaveRepeats` in `update` for it, like any other gate. A rule that
only reads the flag, never the kind, is still fine: the flag alone is always
sound.

## Local and global variants

Each example ships two puzzle links from one component set:

- **local** — `main.js`: the author draws groups; it registers one **line
  component** per group, one end only, no assumption about the line.
- **global** — `main-global.js`: no groups; it splices in the one shared frame
  reader (`examples/_shared/frame-lines.js`, `docs/example-layout.md`) and
  registers the line component on each line it returns, plus the global-only
  components.

Two files, no "groups present?" switch in one file (#194): each paste carries
only its own variant, and a layout check can hold `main.js` off frame building
and `main-global.js` off `input.groups`.

Components, and who registers them:

| Component | Sees | Local | Global |
|-|-|-|-|
| line component | one clue, one line | yes | yes |
| pair component | both clues of one line | — | yes |
| side component | every clue on one side | — | yes |
| frame component | every clue and line at once | — | slot only |

The line component is byte-identical in both variants. A global-only
component that subsumes the line component replaces it in global: skyscraper's
two-clue DP is a whole-line solver, so its `main-global.js` registers the DP
per line and no line component (#206). The frame component is
a named slot: an example fills it only with a deduction that clears the timing
bar (`docs/real-app-timing.md`).

Skyscraper's local variant ships the one-sided DP: a sweep over `(position,
tallest so far, visible count)`, sound on every kind, no gate, and exact for a
line whose cells are tied to nothing but their own candidates. It replaced the
running cap of #196 once it cleared the timing bar (#206, #241). The two-clue
DP is a pair shape, registered only where both ends are clues (the global
variant and the chosen lane), gated on `oneToN`.

## The chosen lane

A third lane, `main-chosen.js`, for a setter who wants only some ring
cells to be clues (#1066). The constraint takes **one** drawn group: the ring
cells to activate. Each is a clue that reads its whole row or column inward,
as in global; a ring cell outside the group is not a clue and nothing here
constrains it, so two outside-clue rules can share one ring, each with its own
group. It ships no puzzle link of its own; the combiner (`tools/combiner/`)
puts each outside-clue rule on it, nothing chosen yet, when a board has two or
more.

It splices in `examples/_shared/chosen-lines.js`, which filters the global
frame to the chosen clues and the pairs to those chosen at both ends:

- an empty group, or none, activates nothing;
- a corner, an interior cell or a second group is **refused**:
  `examples/_shared/RefuseSelectionComponent.js` stops the solve and the app
  prints the reason. Nothing else is registered.

A paste of `main-chosen.js` needs the components below, `RefuseSelectionComponent`
in every one; without it the paste fails on its first run:

| Example | Components | When each registers |
|-|-|-|
| numbered-rooms | `NumberedRoomsComponent`, `RefuseSelectionComponent` | per chosen clue |
| outside-sudoku | `OutsideSudokuComponent`, `RefuseSelectionComponent` | per chosen clue |
| running-start | `RunningStartComponent`, `RunningStartPairComponent`, `RefuseSelectionComponent` | per chosen clue; per line chosen at both ends |
| skyscraper | `SkyscraperPairComponent`, `SkyscraperOneSidedComponent`, `RefuseSelectionComponent` | per line chosen at both ends; per clue whose far end is not chosen |
| hit-counts | `HitCountsPairComponent`, `HitCountsComponent`, `SideSumComponent`, `SideHitMatchingComponent`, `RefuseSelectionComponent` | per line chosen at both ends; per clue whose far end is not chosen; per side with every clue chosen |

Skyscraper's pair component checks nothing on a line that is not 1 to its own
length, so a frame with such lines takes `main-chosen-one-sided.js`, which needs
`SkyscraperOneSidedComponent` and `RefuseSelectionComponent` and registers the
first per chosen clue.

`examples/_shared/chosen-backends.test.mjs` holds it: a group of the whole ring
registers exactly what `main-global.js` does.

It is a file of its own for the same reason `main.js` and `main-global.js` are
two. It reads `input.groups` and builds the frame, so the layout check that
holds those apart does not read it.

## Harness

A component with an `ALLOW_TIES` constant is fuzzed under both readings:
`makeIo(here).load(file, names, src => patchSource(src, TIES_FLAG, ...))`
loads the file with the constant flipped the way an author would flip it in
the pasted segment, and `patchSource` throws if the flag line is gone.

`harness-lib.mjs`'s `makePuzzleApi` answers `getCellsCanHaveRepeats(cells)`
from the houses the case declares (`makePuzzle(..., { houses })`, with
`housesOf(kind, cells)` for one line), never inferred from the digits: false
exactly when one house holds every queried cell, so a clue cell passed into
the query reads as "may repeat", as in the app. Both the soundness mock and
recovery-lib's candidate state serve that one API. One shared
`makeLine(rnd, kind, n, D)` builds one of three fill shapes: a bare line
(random digits, any length, may repeat), a house (`n` distinct digits,
`n < D`), or a full house (a permutation of `1..D`, a house with `oneToN`).
The shapes are fixtures, not `lineKind` kinds: the full house is there so a
rule gated on `oneToN` fires. Every example's soundness harness fuzzes all
three shapes — except one whose component has no gate at all, which may
enumerate bare fills alone: every house and full-house fill is also a bare
fill, so the bare enumeration already covers the other two. Outside Sudoku's
membership rule is that case (#260); a component that reads
`getCellsCanHaveRepeats` anywhere must fuzz all three.
