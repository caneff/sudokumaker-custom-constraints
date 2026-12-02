// Main code of the #1068 probe constraint: hands the component the whole board
// and the lines to ask about -- row 1, column 1 and each drawn group.
const { width, height } = puzzle.spec.size
const board = Array.from({ length: width * height }, (_, i) => i)
const [bent, inBox] = input.groups.map(g => g.cells)
puzzle.addConstraintComponent(new RepeatProbeComponent('Repeat probe', board, width, [
  ['row', board.slice(0, width)],
  ['column', board.filter(id => id % width === 0)],
  ['bent line', bent],
  ['one-box diagonal', inBox]
]))
