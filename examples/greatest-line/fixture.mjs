// The Greatest Line rule on a full line, for the harnesses' own oracles: some
// cell beats the sum of the two largest other cells. Written from the rules
// text, not from the component, so a harness that checks the component
// against it is not checking the component against itself.
export function greatestLineHolds (digits) {
  return digits.some((g, i) => {
    const rest = digits.filter((_, j) => j !== i).sort((a, b) => b - a)
    return g > rest[0] + rest[1]
  })
}

// A random legal line of `n` cells over lo..hi: the greatest cell's value v,
// the largest other value m (at most v - 1 - lo, so a second cell still fits),
// and every remaining cell at most min(m, v - 1 - m), so the top two of the
// rest sum below v. Returns null when lo..hi leaves no room (v - 1 - m < lo).
export function legalLine (rnd, n, lo, hi) {
  const draw = (a, b) => a + ((rnd() * (b - a + 1)) | 0)
  for (let tries = 0; tries < 100; tries++) {
    const v = draw(lo, hi)
    if (v - 1 - lo < lo) continue
    const m = draw(lo, v - 1 - lo)
    const cap = Math.min(m, v - 1 - m)
    if (cap < lo) continue
    const line = [v, m]
    while (line.length < n) line.push(draw(lo, cap))
    for (let i = line.length - 1; i > 0; i--) {
      const j = (rnd() * (i + 1)) | 0
      ;[line[i], line[j]] = [line[j], line[i]]
    }
    return line
  }
  return null
}
