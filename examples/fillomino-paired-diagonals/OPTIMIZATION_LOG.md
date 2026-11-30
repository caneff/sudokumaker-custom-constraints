# Paired diagonal fillomino — optimization log

This example has no component of its own: it registers the fillomino example's
`FillominoComponent` once and the shared `PairedDiagonalComponent`
(`examples/_shared/`, spec #1043) once per pair of clues. The one tuning knob
the pair component has, `EXACT_LENGTH_CAP`, is set from the 9x9 example's timing
rows (`examples/paired-diagonals/OPTIMIZATION_LOG.md`); this board's own
`just time` row, which re-checks it on a board with diagonals past the cap, is in
the README's `## Timing`.

| Variant | Kept / rejected | Numbers | Commit |
|---|---|---|---|
