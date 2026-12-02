//! Skyscrapers on chosen clues: one drawn group holds the ring cells that are
//! clues. Each reads its whole row or column inward. A line chosen at both
//! ends gets the two-clue DP, as in main-global.js; one chosen at a single end
//! gets the one-sided DP, since the cell at its far end is not a clue.
// #include ../_shared/chosen-lines.js

const { lines, pairs } = chosenFrame(puzzle, input.groups)
const paired = new Set()

for (const { a, b } of pairs) {
  paired.add(a.clue).add(b.clue)
  const name = `the skyscraper clues at ${helpers.naming.getCellName(a.clue)} and ${helpers.naming.getCellName(b.clue)}`
  puzzle.addConstraintComponent(
    new SkyscraperPairComponent(name, a.clue, b.clue, a.line))
}

for (const g of lines) {
  if (paired.has(g.clue)) continue
  const name = `the skyscraper clue at ${helpers.naming.getCellName(g.clue)}`
  puzzle.addConstraintComponent(new SkyscraperOneSidedComponent(name, g.clue, g.line))
}
