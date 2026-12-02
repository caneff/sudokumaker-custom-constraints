/* eslint-disable no-unused-vars -- setParams/update/validate/getAffectedCells are the component API SudokuMaker calls by name, not dead code */
//! Refuses a selection the constraint cannot read. It deduces nothing: it
//! stops the solve with the reason, which the app shows with the cells.

function getAffectedCells (cells, reason) {
  return cells
}

function setParams (instance, cells, reason) {
  instance.reason = reason
}

function * update (instance, puzzle) {
  yield puzzle.stop(instance.reason, instance.cells)
}

function validate () {
  return false
}
