// #include ../_shared/frame-lines.js
// #include side-components.js

const lines = frameLines(puzzle)

//! `framePairs` hands over the two ends of each line -- left with right on a
//! row, top with bottom on a column -- and `a.line` is the line read inward from
//! clue `a`.
for (const { a, b } of framePairs(lines)) {
  const name = `the hit-count clues at ${helpers.naming.getCellName(a.clue)} and ${helpers.naming.getCellName(b.clue)}`
  puzzle.addConstraintComponent(new HitCountsPairComponent(name, a.clue, b.clue, a.line))
}

addSideComponents(puzzle, lines, lines)
