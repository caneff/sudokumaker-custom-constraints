//! Skyscrapers on chosen clues, for a frame whose lines are not all 1 to their
//! own length: one drawn group holds the ring cells that are clues. Each reads
//! its whole row or column inward.
//!
//! The two-clue component of main-chosen.js checks nothing on such a line, so
//! every clue gets the one-sided DP, which assumes nothing about its line.
// #include ../_shared/chosen-lines.js

for (const { clue, line } of chosenFrame(puzzle, input.groups).lines) {
  const name = `the skyscraper clue at ${helpers.naming.getCellName(clue)}`
  puzzle.addConstraintComponent(new SkyscraperOneSidedComponent(name, clue, line))
}
