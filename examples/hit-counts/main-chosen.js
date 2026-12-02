//! Hit Counts on chosen clues: one drawn group holds the ring cells that are
//! clues. Each reads its whole row or column inward. A line chosen at both ends
//! gets the pair component, one chosen at a single end the one-clue component,
//! and a side with every clue chosen gets the two side components.
// #include ../_shared/chosen-lines.js
// #include side-components.js

const { all, lines, pairs } = chosenFrame(puzzle, input.groups)
const paired = new Set()

for (const { a, b } of pairs) {
  paired.add(a.clue).add(b.clue)
  const name = `the hit-count clues at ${helpers.naming.getCellName(a.clue)} and ${helpers.naming.getCellName(b.clue)}`
  puzzle.addConstraintComponent(new HitCountsPairComponent(name, a.clue, b.clue, a.line))
}

for (const g of lines) {
  if (paired.has(g.clue)) continue
  const name = `the hit-count clue at ${helpers.naming.getCellName(g.clue)}`
  puzzle.addConstraintComponent(new HitCountsComponent(name, g.clue, g.line))
}

addSideComponents(puzzle, all, lines)
