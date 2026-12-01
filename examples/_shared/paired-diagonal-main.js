//! Main code for paired diagonal clues (spec #1043): one group per clue, its
//! value the clue and its cells the diagonal in order from the arrow. Groups
//! with the same value are one pair, and each pair gets one
//! `PairedDiagonalComponent`. A value on other than two clues is no pair: it
//! gets a component that stops the solve with a message naming the value and
//! its clue count, so the app shows why, and every well-formed pair still
//! registers. A throw here would only reach the console, and the puzzle would
//! solve as if it had no clues.

const diagonalsByValue = new Map()
for (const g of input.groups) {
  if (!diagonalsByValue.has(g.value)) diagonalsByValue.set(g.value, [])
  diagonalsByValue.get(g.value).push(g.cells)
}
for (const [value, diagonals] of diagonalsByValue) {
  const name = `the paired diagonal clues ${value}`
  if (diagonals.length === 2) {
    const [cellsA, cellsB] = diagonals
    puzzle.addConstraintComponent(new PairedDiagonalComponent(name, value, cellsA, value, cellsB))
  } else {
    const refusal = `Paired diagonal clues: the value ${value} is on ${diagonals.length} clues, not 2`
    puzzle.addConstraintComponent(new PairedDiagonalComponent(name, value, diagonals.flat(), value, [], refusal))
  }
}
