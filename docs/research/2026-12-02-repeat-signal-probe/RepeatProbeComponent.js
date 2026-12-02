// The instrumented constraint of the #1068 probe. It removes nothing: on its
// first update, when every constraint is registered (docs/gotchas.md #6), it
// logs one '[probe] {...}' line with the solver's answers.

function getAffectedCells (board, width, lines) {
  return board
}

function setParams (instance, board, width, lines) {
  instance.board = board
  instance.width = width
  instance.lines = lines
}

function * update (instance, puzzle) {
  if (instance.said) return
  instance.said = true
  const { board, width, lines } = instance
  const answer = {}
  for (const [label, cells] of lines) answer[label] = puzzle.getCellsCanHaveRepeats(cells)
  const height = board.length / width
  const tally = (count, cellsOf) => {
    let repeat = 0
    for (let i = 0; i < count; i++) if (puzzle.getCellsCanHaveRepeats(cellsOf(i))) repeat++
    return repeat === count ? 'all' : repeat === 0 ? 'none' : `${repeat} of ${count}`
  }
  answer['rows that can repeat'] = tally(height, r => board.slice(r * width, (r + 1) * width))
  answer['columns that can repeat'] = tally(width, c => board.filter(id => id % width === c))
  answer.seenCells = board.reduce((n, id) => n + puzzle.getCellsSeenByCell(id).size, 0)
  console.log('[probe] ' + JSON.stringify(answer))
}
