// Fillomino on the grid inside a ring of clue cells, as the rule alone: the
// outside-clue constraints come beside it. No groups are drawn.
//
// The component finds a cell's neighbours from its place in the list, so the
// list must be the grid row by row. The left-clue lines are exactly that.
// #include ../_shared/frame-lines.js

const rows = frameLines(puzzle).filter(g => g.side === 'L').map(g => g.line)
puzzle.addConstraintComponent(new FillominoComponent('Fillomino', rows.flat(), rows[0].length, rows.length))
