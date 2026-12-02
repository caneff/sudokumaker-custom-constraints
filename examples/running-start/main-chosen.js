// Running Start on chosen clues: one drawn group holds the ring cells that are
// clues. Each reads its whole row or column inward, as in main-global.js.
// #include ../_shared/chosen-lines.js

const { lines, pairs } = chosenFrame(puzzle, input.groups)

for (const g of lines) {
  const name = `the running-start clue at ${helpers.naming.getCellName(g.clue)}`
  puzzle.addConstraintComponent(new RunningStartComponent(name, g.clue, g.line))
}

// A pair needs both ends of its line chosen. `a.line` is read inward from clue
// `a`, the orientation the pair takes for its first clue.
for (const { a, b } of pairs) {
  const name = `the running-start clues at ${helpers.naming.getCellName(a.clue)} and ${helpers.naming.getCellName(b.clue)}`
  puzzle.addConstraintComponent(
    new RunningStartPairComponent(name, a.clue, b.clue, a.line))
}
