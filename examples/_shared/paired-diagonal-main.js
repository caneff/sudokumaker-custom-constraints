//! Main code for paired diagonal clues (spec #1043): one group per clue, its
//! value the clue and its cells the diagonal in walking order from the arrow.
//! Groups with the same value are one pair, and each pair gets one
//! `PairedDiagonalComponent`. Every value must be on exactly two clues; any
//! other count registers nothing and throws, which the app shows only in the
//! console.

const diagonalsByValue = new Map()
for (const g of input.groups) {
  if (!diagonalsByValue.has(g.value)) diagonalsByValue.set(g.value, [])
  diagonalsByValue.get(g.value).push(g.cells)
}
for (const [value, diagonals] of diagonalsByValue) {
  if (diagonals.length !== 2) {
    throw new RangeError(`Paired diagonal clues: the value ${value} is on ${diagonals.length} clues, not 2`)
  }
}
for (const [value, [cellsA, cellsB]] of diagonalsByValue) {
  puzzle.addConstraintComponent(new PairedDiagonalComponent(`the paired diagonal clues ${value}`, value, cellsA, value, cellsB))
}
