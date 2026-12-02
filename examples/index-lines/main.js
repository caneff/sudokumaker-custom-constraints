// Index Lines: one drawn group per line, its cells listed from the line's
// start. A line of L cells holds the digits 1..L, so each line is checked
// against the digit range first, and the build throws on the first that does
// not fit, before anything is registered. Each line then becomes a house (a
// DifferentDigitsComponent: a custom component cannot say which cells see
// each other, and at L equal to the digit count the built-in becomes a
// HouseComponent) and gets one IndexLinesComponent, which keeps exactly the
// candidates some involution of 1..L allows. Each cell of the line also gets
// one IndexLineRankComponent, which prunes nothing and steers the app's
// guesses to the line with the most open cells.
const { minDigit, maxDigit } = helpers.digits
const lines = input.groups.map(g => ({ cells: g.cells, name: helpers.naming.getLineName('index line', g.cells) }))
for (const { cells, name } of lines) {
  const n = cells.length
  if (minDigit > 1 || n > maxDigit) {
    throw new Error(`${name} has ${n} cells, but the digits 1-${n} are not all in the range ${minDigit}-${maxDigit}`)
  }
}
for (const { cells, name } of lines) {
  puzzle.addConstraintComponent(new DifferentDigitsComponent(name, cells))
  puzzle.addConstraintComponent(new IndexLinesComponent(name, cells))
  for (const cell of cells) puzzle.addConstraintComponent(new IndexLineRankComponent(name, cells, cell))
}
