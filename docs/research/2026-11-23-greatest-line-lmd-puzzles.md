# Greatest Line puzzles on Logic Masters Deutschland

Candidate real-world boards for timing a Greatest Line component
(`just time`). Searched 2026-11-23 via web search and the LMD puzzle pages;
LMD's own search form did not accept scripted queries, so this list is not
exhaustive.

The rule (Dorlir, a.k.a. Prof.Dori, who invented it): "On each line, there is
exactly one cell whose value is greater than the sum of any other two cells on
that line."

## Pure boards — sudoku plus greatest lines, or plus a built-in

| Puzzle | Setter | LMD id | SudokuPad | Extra rules |
|-|-|-|-|-|
| The Greatest Line | Prof.Dori | [000R9F](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000R9F) | https://sudokupad.app/8ui7lv2d7j | none (the original, 2026-02-02) |
| Dorlir's Line | marty_sears | [000RCY](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000RCY) | https://sudokupad.app/d7bws7kqmr | none |
| Quartet | Qodec | [000VFR](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000VFR) | https://sudokupad.app/rf7exik4cu | 3- and 4-cell lines (its SudokuPad puzzle has the standard boxes, not irregular regions: corrected 2026-11-28, #1006) |
| Olive Garden | marty_sears | [000V80](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000V80) | https://sudokupad.app/1afw48xndd | black Kropki dots |

## Seen and set aside

Each changes what a cell's value is, or adds a rule with no SudokuMaker
built-in, so it would time more than the line:

- The Greatest Sum, The Pi Guy, [000UVK](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000UVK) — box-segment sums on the same lines, negative-constraint X.
- The Greatest Pseudocell, Prof.Dori, [000UE5](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000UE5) — pseudo cells.
- Greatest Lies, marty_sears, [000VUI](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000VUI) — liar cells.
- NATMOS 5: Greatest Cypress in Ion, Neokart, [000VON](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000VON) — Knapp Daneben modifier.
- Greatness within Chaos, PrissyP, [000UFW](https://logic-masters.de/Raetselportal/Raetsel/zeigen.php?id=000UFW) — chaos construction, 6x6.

## Not yet checked

- How to bring a SudokuPad board into a SudokuMaker document: answered by
  `examples/greatest-line/convert_sudokupad.py` (#1006), a one-off reader for
  the formats and features these four boards use.
- Marty's Olive Garden page says "quite a few puzzles" use the rule; an LMD
  search for "greatest" in the browser would find more.
