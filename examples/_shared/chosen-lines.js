/* eslint-disable no-unused-vars -- chosenFrame is called by the main-chosen.js that includes this file, not from here */
// The chosen lane's frame: the frame lines whose clue cell the setter selected.
// A paste segment like frame-lines.js, spliced into every main-chosen.js.
//
// #include frame-lines.js

// The selection is one drawn group of ring cells. Returns { all, lines, pairs }:
// the whole frame, the lines whose clue is chosen, and the opposite-end pairs
// with both clues chosen, each in frameLines order. A group with no cells is
// one still being drawn, and nothing chosen activates nothing.
//
// A second group, a corner or an interior cell is refused: nothing is chosen
// and RefuseSelectionComponent stops the solve naming the cells. A throw here
// would reach the browser console only, and skipping the cell would leave the
// setter believing it is a clue.
function chosenFrame (puzzle, groups) {
  // Asked on every run, not only when refusing: a paste without the component
  // would otherwise work until the one selection it has to refuse.
  if (typeof RefuseSelectionComponent !== 'function') {
    throw new Error('paste RefuseSelectionComponent beside main-chosen.js')
  }
  const all = frameLines(puzzle)
  const drawn = groups.filter(g => g.cells.length > 0)
  const cells = drawn.flatMap(g => g.cells.map(c => c | 0))
  const ring = new Set(all.map(g => g.clue))
  const stray = cells.filter(c => !ring.has(c))
  if (drawn.length > 1 || stray.length > 0) {
    const reason = drawn.length > 1
      ? 'the chosen clue cells go in one group, and there is more than one'
      : `not a clue cell of the outer ring: ${stray.map(c => helpers.naming.getCellName(c)).join(', ')}`
    puzzle.addConstraintComponent(
      new RefuseSelectionComponent('the chosen clue cells', drawn.length > 1 ? cells : stray, reason))
    return { all, lines: [], pairs: [] }
  }
  const chosen = new Set(cells)
  return {
    all,
    lines: all.filter(g => chosen.has(g.clue)),
    // Paired off the whole frame: framePairs refuses a filtered list.
    pairs: framePairs(all).filter(({ a, b }) => chosen.has(a.clue) && chosen.has(b.clue))
  }
}
