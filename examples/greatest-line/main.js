// Greatest Line: one component per drawn group. Each group is one line, its
// cells in any order. A group of fewer than 3 cells is left unchecked by the
// component, which logs a warning. Every component watches the whole board:
// its house step reads the cells of the houses the line enters, and which
// houses those are is known only at solve time (gotcha 6). The solver numbers
// the board's cells 0 to width x height - 1 (bundle.claude.js:8648). One more
// component, registered after the lines, gets every line and the board's
// width: the grouped count of high digits across runs of rows and columns
// (#1014).
const board = Array.from({ length: puzzle.width * puzzle.height }, (_, i) => i)
for (const g of input.groups) {
  const name = helpers.naming.getCageName('Greatest Line', g.cells)
  puzzle.addConstraintComponent(new GreatestLineComponent(name, g.cells, board))
}
puzzle.addConstraintComponent(new GreatestLineComponent('Greatest Line', input.groups.map(g => g.cells), board, puzzle.width))
