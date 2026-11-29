// Greatest Line: one component per drawn group. Each group is one line, its
// cells in any order. A group of fewer than 3 cells is left unchecked by the
// component, which logs a warning.
for (const g of input.groups) {
  const name = helpers.naming.getCageName('Greatest Line', g.cells)
  puzzle.addConstraintComponent(new GreatestLineComponent(name, g.cells))
}
