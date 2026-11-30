# Index lines: prior art (catalog and ISS)

Read 2026-11-30, before building an index-line component.

**Rule** (Marty Sears, logic-masters `000JFA`): on an index line, the digit in
the Nth cell from the start marker is the position along the line where digit
N sits. `3214` is valid: cell 1 holds 3, so cell 3 holds 1.

Write `f(i)` for the digit in cell i. The rule says `f(f(i)) = i` for every
position i, so `f` is an **involution** on `{1..L}`. Consequences:

- The line holds exactly the digits `1..L`, each once (an involution is a
  bijection). So `L <= maxDigit`.
- Each cell is either a fixed point (`f(i) = i`) or one half of a swapped pair.
- The number of fixed points has the parity of `L`: an odd line has at least
  one cell holding its own position.

## The catalog implementation (ChinStrap)

Catalog row "Index lines", link `https://tinyurl.com/2499nc33`. Decoded backend,
per line of cells `c1..cL`:

- `ConsecutiveDigitsSetComponent(cells)`, which becomes a `HouseComponent` at
  `L = 9`, else `ConsecutiveDigitsComponent` + `DifferentDigitsComponent`
  (`docs/research/bundle-api-reference.md` § ConsecutiveDigitsSet).
- `PredefinedCandidatesComponent(1..L, cells)`.
- `IndexComponent(i, c_i, cells)` for each i: the indexer `c_i` is filtered to
  the positions still holding candidate i, and a placed indexer places i
  (§ Index).

Input is a raw `groups` list; its rules text says the start cell must be cell
0 and cell numbers must increase along the line, and the start marker is a
separately drawn symbol (type 2002) the setter places by hand.

What the composition propagates: the pairs `c_i ∋ k ⇔ c_k ∋ i` (the two
`IndexComponent`s on the pair), hidden singles of a digit within the line (a
digit with one position left filters its indexer to that position), and
distinctness.

What it misses: anything that needs the whole involution. Witness, `L = 3`:
`c1 = {2,3}`, `c2 = {1,3}`, `c3 = {1,2}`. Every pair is symmetric, no digit
has a single position, no cell is placed, so nothing fires. Yet no involution
fits: an odd line needs a fixed point and every cell has lost its own
position. The state passes the composition and dies only after branching. The
candidates describe the two 3-cycles, which are permutations but not
involutions.

It also costs `L + 2` components per line (`L` `IndexComponent`s plus the
composite's pieces), each called by the solve loop.

## ISS

Local checkout `~/src/iss-stuff/Interactive-Sudoku-Solver` at `ed5688d`.

- No index-line constraint.
- `Indexing` (row/column indexing, `handlers.js:2679`): one handler per control
  cell, same pass as SudokuMaker's `IndexComponent` (filter control to
  positions that still allow the value; drop the value from positions the
  control cannot select). Not stronger than the catalog's composition.
- `ValueIndexing` (`sudoku_constraint.js:2010`): a different rule (an arrow's
  second cell gives the distance to a repeat of the first digit). Not
  applicable.
- Nothing in ISS reasons about involutions or matchings with loops.

## Where a better component can gain

1. **Exact filtering over involutions.** A line has at most 9 cells, and there
   are 2620 involutions of 9 elements, so one component per line can
   enumerate the involutions consistent with the candidates and keep exactly
   the supported ones. That subsumes the pair rule, distinctness, the `1..L`
   set and the parity rule above, and catches the 3-cycle witness at once.
   The repo's prior art for exact filters is `examples/house-gac` and
   `examples/count-digits-gac`.
2. **One component per line instead of `L + 2`.** Fewer `update` calls per
   node; must still pay for itself under `just time`.
3. **Direction from the drawn line.** Take the line as drawn so its first cell
   is the start, and draw the start marker from the same input, removing the
   "cell numbers must increase" setup rule.
