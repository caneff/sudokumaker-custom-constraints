// Numbered Rooms on chosen clues: one drawn group holds the ring cells that
// are clues. Each reads its whole row or column inward, as in main-global.js.
// #include ../_shared/chosen-lines.js

for (const g of chosenFrame(puzzle, input.groups).lines) {
  const name = `the numbered-rooms clue at ${helpers.naming.getCellName(g.clue)}`
  puzzle.addConstraintComponent(new NumberedRoomsComponent(name, g.clue, g.line))
}
