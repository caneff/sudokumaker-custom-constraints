// Index Lines: one drawn group per line, its cells listed from the line's
// start. A line of L cells holds the digits 1..L, so each line is checked
// against the digit range first, and the build throws on the first that does
// not fit, before anything is registered. Each line then gets one exclusion
// group (a DifferentDigitsComponent: a custom component cannot declare one,
// and at L equal to the digit count the built-in becomes a HouseComponent)
// and one IndexLinesComponent, which keeps exactly the candidates some
// involution of 1..L allows.
const { minDigit, maxDigit } = helpers.digits
for (const g of input.groups) {
  const n = g.cells.length
  if (minDigit > 1 || n > maxDigit) {
    throw new Error(`${helpers.naming.getLineName('index line', g.cells)} has ${n} cells, but the digits 1-${n} are not all in the range ${minDigit}-${maxDigit}`)
  }
}
for (const g of input.groups) {
  const name = helpers.naming.getLineName('index line', g.cells)
  puzzle.addConstraintComponent(new DifferentDigitsComponent(name, g.cells))
  puzzle.addConstraintComponent(new IndexLinesComponent(name, g.cells))
}
