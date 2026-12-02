//! Hit Counts on chosen clues: one drawn group holds the ring cells that are
//! clues. Each reads its whole row or column inward. A line chosen at both ends
//! gets the pair component, one chosen at a single end the one-clue component,
//! and a side with every clue chosen gets the two side components.
// #include ../_shared/chosen-lines.js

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

// The lines crossing a side are the whole interior's rows or columns, chosen or
// not: the left and right clues are crossed by the columns, which the top clues
// read, and the top and bottom clues by the rows.
const rows = all.filter(g => g.side === 'L').map(g => g.line)
const cols = all.filter(g => g.side === 'T').map(g => g.line)

const sides = [
  { name: 'left', letter: 'L', across: cols },
  { name: 'right', letter: 'R', across: cols },
  { name: 'top', letter: 'T', across: rows },
  { name: 'bottom', letter: 'B', across: rows }
]

//! The side sum's target n is the line length, not helpers.digits.maxDigit,
//! which the app can set past n when minDigit is 0.
for (const side of sides) {
  const groups = lines.filter(g => g.side === side.letter)
  if (groups.length < all.filter(g => g.side === side.letter).length) continue
  const clueCells = groups.map(g => g.clue)
  puzzle.addConstraintComponent(
    new SideSumComponent(`the clue sum on the ${side.name} side`, clueCells, side.across.length, side.across))
  puzzle.addConstraintComponent(
    new SideHitMatchingComponent(`the hit matching on the ${side.name} side`, clueCells, groups.map(g => g.line)))
}
