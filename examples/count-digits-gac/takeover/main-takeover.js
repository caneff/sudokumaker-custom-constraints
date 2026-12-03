/* global CountDigitsComponent, CountDigitComponent, CountDigitsGacComponent -- constructors the app injects into main code */
// "Stronger count and required digits": the MAIN CODE of a custom constraint
// that draws nothing. It finds the app's own CountDigits and RequiredDigits
// rules already on the board and registers the stronger components over the
// same cells (../CountDigitsGacComponent.js, ../RequiredDigitsGacComponent.js,
// both in this constraint's component boxes).
//
// What registers those rules:
//   - RequiredDigits: a quadruple, a look-and-say cage, and any custom
//     constraint that builds a RequiredDigitsComponent;
//   - CountDigits, CountDigit: a custom constraint that builds one. No element
//     of the app's own does.
//
// KEEP THIS CONSTRAINT LAST in the Elements list. The app registers elements
// from the top down and main code runs once, so a rule listed below this one
// does not exist yet when it looks. Such a rule keeps its built-in strength.
//
// Out of reach, wherever it is listed: a rule another component builds while
// the solver is already running (a counting circle's required digits, say).
//
// The built-in component stays registered beside the new one. The rule is the
// same twice over, so the board loses nothing: the app's own logic steps still
// read the built-in's required digits, which no custom component can give them.

// Collected before anything is registered: the sets read here are the live ones
// the new components join.
const rules = new Set()
for (let row = 0; row < puzzle.height; row++) {
  for (let column = 0; column < puzzle.width; column++) {
    for (const rule of puzzle.getConstraintComponentsAt(puzzle.getCellAt(column, row))) rules.add(rule)
  }
}

function countDigits (rule) {
  return new CountDigitsGacComponent(rule.name, rule.digits, rule.counterCell, rule.targetCells)
}

function stronger (rule) {
  if (rule instanceof RequiredDigitsComponent) return new RequiredDigitsGacComponent(rule.name, rule.values, rule.cellIds)
  if (rule instanceof CountDigitsComponent) return countDigits(rule)
  // The one-digit form is a wrapper the solver swaps for a CountDigits when it
  // starts; asking it now is the only way to read its digit.
  if (rule instanceof CountDigitComponent) return countDigits(rule.getComponents())
  return null
}

for (const rule of rules) {
  // The stronger components refuse some shapes the built-ins take (a very wide
  // group). Such a rule keeps its built-in; the rest are still upgraded.
  try {
    const component = stronger(rule)
    if (component !== null) puzzle.addConstraintComponent(component)
  } catch (error) {
    console.warn(`${rule.name} keeps its built-in strength: ${error.message}`)
  }
}
