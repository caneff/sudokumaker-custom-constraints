/* eslint-disable no-unused-vars -- addSideComponents is called by the main file that includes this one */
// The two side components, for every side whose clues are all in `clued`:
// main-global.js passes the whole frame, main-chosen.js the chosen lines.
//
// The interior's rows and columns ARE the frame's lines, so the lines that
// CROSS one side are read off `all` -- the left and right clues are crossed by
// the columns, which is what the top clues read, and the top and bottom clues
// by the rows, which is what the left clues read. The side sum's proof runs
// over those crossing lines, not the clued ones.
//
//! The side sum's target n is the line length, not helpers.digits.maxDigit,
//! which the app can set past n when minDigit is 0.
function addSideComponents (puzzle, all, clued) {
  const on = (lines, side) => lines.filter(g => g.side === side)
  const rows = on(all, 'L').map(g => g.line)
  const cols = on(all, 'T').map(g => g.line)
  for (const [name, side, across] of [['left', 'L', cols], ['right', 'R', cols], ['top', 'T', rows], ['bottom', 'B', rows]]) {
    const groups = on(clued, side)
    if (groups.length < on(all, side).length) continue
    const clueCells = groups.map(g => g.clue)
    puzzle.addConstraintComponent(
      new SideSumComponent(`the clue sum on the ${name} side`, clueCells, across.length, across))
    puzzle.addConstraintComponent(
      new SideHitMatchingComponent(`the hit matching on the ${name} side`, clueCells, groups.map(g => g.line)))
  }
}
