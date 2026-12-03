/* global CountDigitsComponent, CountDigitComponent, CountDigitsGacComponent -- constructors the app injects into main code */
// "Stronger count and required digits": the MAIN CODE of a custom constraint
// that draws nothing. It finds the app's own CountDigits and RequiredDigits
// components already on the board and registers the stronger components over the
// same cells (../CountDigitsGacComponent.js, ../RequiredDigitsGacComponent.js,
// both in this constraint's component boxes).
//
// What registers those components:
//   - RequiredDigits: a quadruple, a look-and-say cage, and any custom
//     constraint that builds a RequiredDigitsComponent;
//   - CountDigits, CountDigit: a custom constraint that builds one. No element
//     of the app's own does.
//
// KEEP THIS CONSTRAINT LAST in the Elements list. The app registers elements
// from the top down and main code runs once, so a component of a rule listed
// below this one does not exist yet when it looks. Such a rule keeps its built-in strength.
//
// Out of reach, wherever it is listed: a component another one builds while
// the solver is already running (a counting circle's required digits, say).
//
// The built-in component stays registered beside the new one. The rule is the
// same twice over, so the board loses nothing: the app's own logic steps still
// read the built-in's required digits, which no custom component can give them.

// Collected before anything is registered: the sets read here are the live ones
// the new components join.
const builtIns = new Set()
for (let row = 0; row < puzzle.height; row++) {
  for (let column = 0; column < puzzle.width; column++) {
    for (const component of puzzle.getConstraintComponentsAt(puzzle.getCellAt(column, row))) builtIns.add(component)
  }
}

function countDigits (builtIn) {
  // `+` reads the digit set as the built-in's own `&` does.
  return new CountDigitsGacComponent(builtIn.name, +builtIn.digits, builtIn.counterCell, builtIn.targetCells)
}

function stronger (component) {
  if (component instanceof RequiredDigitsComponent) return new RequiredDigitsGacComponent(component.name, component.values, component.cellIds)
  if (component instanceof CountDigitsComponent) return countDigits(component)
  // The one-digit form is a wrapper the solver swaps for a CountDigits when it
  // starts; asking it now is the only way to read its digit.
  if (component instanceof CountDigitComponent) return countDigits(component.getComponents())
  return null
}

for (const builtIn of builtIns) {
  try {
    const component = stronger(builtIn)
    if (component !== null) puzzle.addConstraintComponent(component)
  } catch (error) {
    // A RangeError is a stronger component refusing a shape the built-in takes
    // (a very wide group): that one keeps its built-in, and the rest are still
    // upgraded. Anything else is a fault, and goes to the app's error log.
    if (!(error instanceof RangeError)) throw error
    console.warn(`${builtIn.name} keeps its built-in strength: ${error.message}`)
  }
}
