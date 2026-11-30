/* eslint-disable no-unused-vars -- read by the components that include this file, not from here */
// The two readings of a paired diagonal clue (spec #1043), one copy, spliced
// in by `// #include ../_shared/paired-diagonal.js`. Not a module: the app
// runs the assembled component as a bare script. The CP-SAT model of the same
// readings is paired_diagonal_model.py; paired_diagonal_model.test.py holds the
// two to the same fillings.
//
// A clue is a string of decimal digits and `values` are the whole values of a
// diagonal's cells. A clue that is not all digits (or is empty) fails to
// parse and satisfies neither reading. Repeats are allowed under both.
//
//   littleKillerReading  the values add up to the clue read as a plain number,
//                        so `03` means 3.
//   lookAndSayReading    the clue is count-digit pairs, so `2315` is two 3s and
//                        one 5. Every decimal digit of every value is counted
//                        on its own, a value has no leading zeros and 0 counts
//                        like any digit. A count of 0 forbids the digit
//                        anywhere, inside a multi-digit value too. A digit the
//                        clue does not name is free. An odd-length clue, or one
//                        naming a digit twice, is false.
//   pairReading          one clue satisfies only the sum reading, the other
//                        only the look-and-say reading, either way round.

// No regex literal: the link builder's minifier cannot tell one from a division.
function clueParses (clue) {
  if (clue.length === 0) return false
  for (const ch of clue) if (ch < '0' || ch > '9') return false
  return true
}

function littleKillerReading (clue, values) {
  if (!clueParses(clue)) return false
  let total = 0
  for (const v of values) total += v
  return total === Number(clue)
}

function lookAndSayReading (clue, values) {
  if (!clueParses(clue) || clue.length % 2 !== 0) return false
  const counts = new Array(10).fill(0)
  for (const v of values) for (const ch of String(v)) counts[ch.charCodeAt(0) - 48]++
  const named = new Array(10).fill(false)
  for (let i = 0; i < clue.length; i += 2) {
    const digit = clue.charCodeAt(i + 1) - 48
    if (named[digit]) return false
    named[digit] = true
    if (counts[digit] !== clue.charCodeAt(i) - 48) return false
  }
  return true
}

function pairReading (clueA, valuesA, clueB, valuesB) {
  const killerOnly = (clue, values) => littleKillerReading(clue, values) && !lookAndSayReading(clue, values)
  const sayOnly = (clue, values) => lookAndSayReading(clue, values) && !littleKillerReading(clue, values)
  return (killerOnly(clueA, valuesA) && sayOnly(clueB, valuesB)) ||
    (killerOnly(clueB, valuesB) && sayOnly(clueA, valuesA))
}
