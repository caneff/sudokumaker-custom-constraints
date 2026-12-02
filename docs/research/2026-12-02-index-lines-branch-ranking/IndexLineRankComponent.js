/* eslint-disable no-unused-vars -- getAffectedCells/setParams/update are the component API SudokuMaker calls by name, not dead code */
//! Index Lines, branch ranking. Built for #1063, measured and NOT shipped
//! (README.md here). This component removes no candidate. It is
//! here to be counted: where the app has to guess, it takes the cell with the
//! fewest candidates and, among equals, the one with the most components on it
//! (a cell with 3 or more candidates counts as 3).
//!
//! main.js registers one per cell of a line, each over the whole line, and
//! each drops itself once its own cell is placed. So every cell of a line
//! carries one component for each cell of that line still open, and among
//! equals the app guesses first on the line with the most open cells. The
//! catalog's composition ranks its cells the same way, through its one Index
//! per cell. Without this count IndexLinesComponent's stronger pruning left
//! 18 of 30 zero-given boards with a larger search than the catalog's.

function getAffectedCells (line) {
  return line
}

function setParams (instance, line, cell) {
  instance.cell = cell
}

function * update (instance, puzzle) {
  if (puzzle.getValue(instance.cell) !== undefined) yield puzzle.removeComponent()
}
