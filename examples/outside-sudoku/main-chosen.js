// Outside Sudoku on chosen clues: one drawn group holds the ring cells that
// are clues. Each reads its whole row or column inward, as in main-global.js.
// #include ../_shared/chosen-lines.js
// #include window-length.js

for (const g of chosenFrame(puzzle, input.groups).lines) {
  const name = `the outside-sudoku clue at ${helpers.naming.getCellName(g.clue)}`
  puzzle.addConstraintComponent(new OutsideSudokuComponent(name, g.clue, g.line, windowLength(puzzle, g.line)))
}
