# Branch points and Node time of Index Lines backends over the hunted
# zero-given boards: the catalog's composition, the component alone, and three
# ways of adding rank components, which only count in the app's branch-cell
# ranking.
#
#   uv run docs/research/2026-12-02-index-lines-branch-ranking/variants.py \
#       docs/research/2026-12-02-index-lines-branch-ranking/boards.jsonl \
#       catalog alone static retire remove

import json
import math
import pathlib
import subprocess
import sys
import time

ROOT = next(
    d for d in pathlib.Path(__file__).resolve().parents if (d / "justfile").is_file()
)
HERE = pathlib.Path(__file__).resolve().parent
EX = ROOT / "examples" / "index-lines"
sys.path.insert(0, str(EX))

import build_link
from sm_document import find_constraint

PLAIN = "  puzzle.addConstraintComponent(new IndexLinesComponent(name, cells))\n"
# `retire`: one rank component per cell of the line, over the whole line, that
# drops itself once its cell is placed (IndexLineRankComponent.js beside this).
RETIRE = (
    PLAIN
    + "  for (const cell of cells) puzzle.addConstraintComponent(new IndexLineRankComponent(name, cells, cell))\n"
)
# `static`: as many, never dropped, with no update at all.
STATIC = "function getAffectedCells (cells) { return cells }\n"
# `remove`: the line's own component drops them, through the undocumented
# puzzle.state, so the rank components need no update.
REMOVE = """  const ranks = cells.map(() => new IndexLineRankComponent(name, cells))
  for (const r of ranks) puzzle.addConstraintComponent(r)
  puzzle.addConstraintComponent(new IndexLinesComponent(name, cells, ranks))
"""
SWEEP = """  for (let i = 0; i < instance.line.length; i++) {
    const rank = instance.ranks[i]
    if (puzzle.getValue(instance.line[i]) !== undefined && puzzle.state.constraintComponents.has(rank)) puzzle.state.removeConstraintComponent(rank)
  }
"""


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def doc(lines, variant):
    if variant == "catalog":
        return build_link.board_doc(lines, {}, "x", catalog=True)
    d = build_link.board_doc(lines, {}, "x")
    if variant == "alone":
        return d
    definition = find_constraint(d, build_link.CONSTRAINT_NAME)["definition"]
    main = (EX / "main.js").read_text()
    (line,) = definition["components"]
    rank = {"type": "code", "name": "IndexLineRankComponent"}
    definition["components"] = [line, rank]
    if variant == "retire":
        rank["code"] = (HERE / "IndexLineRankComponent.js").read_text()
        definition["backend"]["code"] = replace_once(main, PLAIN, RETIRE)
        return d
    rank["code"] = STATIC
    if variant == "static":
        definition["backend"]["code"] = replace_once(main, PLAIN, RETIRE)
        return d
    assert variant == "remove", variant
    definition["backend"]["code"] = replace_once(main, PLAIN, REMOVE)
    source = (EX / "IndexLinesComponent.js").read_text()
    source = replace_once(
        source,
        "function setParams (instance, line) {\n",
        "function setParams (instance, line, ranks) {\n  instance.ranks = ranks\n",
    )
    anchor = "  const { line } = instance\n  const n = line.length\n  // Digits"
    line["code"] = replace_once(source, anchor, SWEEP + anchor)
    return d


def main():
    path, variants = sys.argv[1], sys.argv[2:]
    assert variants[0] == "catalog", "ratios are read against the first, the catalog"
    counter = subprocess.Popen(
        ["node", str(ROOT / "examples/_shared/bundle-search-count.mjs"), "200000"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    seen = {v: [] for v in variants}
    for text in pathlib.Path(path).read_text().splitlines():
        board = json.loads(text)
        lines = [[tuple(c) for c in x] for x in board["lines"]]
        row = []
        for v in variants:
            start = time.perf_counter()
            counter.stdin.write(json.dumps(doc(lines, v)) + "\n")
            counter.stdin.flush()
            r = json.loads(counter.stdout.readline())
            r["ms"] = (time.perf_counter() - start) * 1000
            assert r.get("solutions") == 1 and not r["capped"], (board["k"], v, r)
            seen[v].append(r)
            row.append(f"{v}={r['branchPoints']}/{r['ms']:.0f}ms")
        print(board["k"], *row, flush=True)
    base = seen["catalog"]
    for v in variants:
        pairs = list(zip(seen[v], base, strict=True))
        geo = {
            key: math.exp(sum(math.log(a[key] / b[key]) for a, b in pairs) / len(pairs))
            for key in ("branchPoints", "ms")
        }
        print(
            f"{v}: branch points geo {geo['branchPoints']:.3f},"
            f" fewer on {sum(a['branchPoints'] < b['branchPoints'] for a, b in pairs)}"
            f"/{len(pairs)}, total {sum(a['branchPoints'] for a, _ in pairs)};"
            f" ms geo {geo['ms']:.3f}, total {sum(a['ms'] for a, _ in pairs):.0f}"
        )
    counter.stdin.close()
    counter.wait()


if __name__ == "__main__":
    main()
