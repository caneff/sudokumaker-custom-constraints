//! Skyscrapers with interactive outside clues, on a whole-grid frame whose
//! lines are not all 1 to their own length: a grid that is not square, or one
//! with more digits than cells in a line. No groups are drawn: the frame lines
//! come from the shared reader below.
//!
//! The two-clue component of main-global.js checks nothing on such a line, so
//! every clue gets the one-sided DP, which assumes nothing about its line.
// #include ../_shared/frame-lines.js

for (const { clue, line } of frameLines(puzzle)) {
  const name = `the skyscraper clue at ${helpers.naming.getCellName(clue)}`
  puzzle.addConstraintComponent(new SkyscraperOneSidedComponent(name, clue, line))
}
