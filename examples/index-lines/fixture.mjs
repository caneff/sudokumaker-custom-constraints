// The Index Lines rule, stated apart from IndexLinesComponent.js for the tests
// that check the component against it: the digit in cell i (1-based) is the
// position of digit i, so a line's digits are an involution of 1..L.

// Whether `digits` (one per cell, in line order) keeps the rule.
export function indexLineHolds (digits) {
  const n = digits.length
  return digits.every((d, i) => d >= 1 && d <= n && digits[d - 1] === i + 1)
}

// Every involution of 1..n, each as its digits in line order.
export function involutions (n) {
  const out = []
  const f = new Array(n).fill(0)
  const go = () => {
    const i = f.indexOf(0)
    if (i < 0) { out.push(f.slice()); return }
    f[i] = i + 1; go(); f[i] = 0
    for (let j = i + 1; j < n; j++) {
      if (f[j] !== 0) continue
      f[i] = j + 1; f[j] = i + 1; go(); f[i] = 0; f[j] = 0
    }
  }
  go()
  return out
}

// A random involution of 1..n: positions are taken in a random order, and
// each still open one is fixed or swapped with another open one at even odds.
export function randomInvolution (rnd, n) {
  const f = new Array(n).fill(0)
  const order = Array.from({ length: n }, (_, i) => i).sort(() => rnd() - 0.5)
  for (const i of order) {
    if (f[i] !== 0) continue
    const open = order.filter(j => j !== i && f[j] === 0)
    if (open.length > 0 && rnd() < 0.5) {
      const j = open[(rnd() * open.length) | 0]
      f[i] = j + 1; f[j] = i + 1
    } else f[i] = i + 1
  }
  return f
}
