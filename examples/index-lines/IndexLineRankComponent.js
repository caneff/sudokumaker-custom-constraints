/* eslint-disable no-unused-vars -- getAffectedCells/setParams/update are the component API SudokuMaker calls by name, not dead code */
//! Index Lines, branch ranking. This component removes no candidate. It is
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
//! most boards of a set of 30 with a larger search than the catalog's
//! (OPTIMIZATION_LOG.md).

function getAffectedCells (line) {
  return line
}

function setParams (instance, line, cell) {
  instance.cell = cell
}

function * update (instance, puzzle) {
  if (puzzle.getValue(instance.cell) !== undefined) yield puzzle.removeComponent()
}
