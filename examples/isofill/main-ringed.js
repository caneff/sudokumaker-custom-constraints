//! ISOFILL on the grid inside a ring of clue cells, as the rule alone: the
//! outside-clue constraints come beside it. No groups are drawn.
//!
//! The component finds neighbours by index arithmetic, so its cell list must be
//! the grid row by row. The left-clue lines are exactly that.
// #include ../_shared/frame-lines.js

//! The lowest digit of the grid. A constraint whose clues need a lower one
//! (Hit Counts' 0) widens the board's range and keeps that digit out of the
//! grid: write the grid's own lowest digit here then.
const LOWEST_DIGIT = helpers.digits.minDigit

const rows = frameLines(puzzle).filter(g => g.side === 'L').map(g => g.line)
puzzle.addConstraintComponent(new IsofillComponent('ISOFILL', rows.flat(), rows[0].length, rows.length, LOWEST_DIGIT))
