# Hunt a pure Index Lines 9x9 (givens + index lines, no other rule) that the
# app's search branches on, for timing the catalog composition against
# IndexLinesComponent (#1054, criterion 3).
#
#   uv run docs/research/2026-12-01-index-lines-timing-hunt/hunt_index_lines.py --seed S --candidates N --progress FILE \
#       --best FILE [--target-branch 50] [--target-ms 200] [--lines 4-6] [--len 4-9]
#
# Per candidate: a random layout of disjoint orthogonally connected lines, a
# random solution from CP-SAT (the repo model, index_model.build_model), then
# givens removed greedily in random order while the board stays unique (one
# has_second_solution call per removal, one worker). The minimal board is
# built on the catalog backend (build_link.board_doc(catalog=True)) and on the
# component, and each goes through the app's own search in Node
# (examples/_shared/bundle-search-count.mjs). One JSON line per candidate goes
# to --progress; the board with the most catalog branch points goes to --best
# in gen.json's shape. Stops at the first board meeting both targets, or after
# --candidates.

import argparse
import json
import pathlib
import random
import subprocess
import sys
import time

# The repo root: the nearest ancestor holding the justfile, so the script runs
# from .scratch/ or from its docs/research snapshot alike.
ROOT = next(
    d for d in pathlib.Path(__file__).resolve().parents if (d / "justfile").is_file()
)
EX = ROOT / "examples" / "index-lines"
sys.path.insert(0, str(EX))

import build_link
from index_model import N, build_model, rows_of
from sudoku_kit.cpsat import SOLVED, has_second_solution, solver

LIMIT = 60
CAP = 20000
AUTHOR = "a CP-SAT hunt (#1054)"


def random_layout(rnd, n_lines, lengths):
    """Disjoint orthogonal self-avoiding paths, or None when a walk gets stuck."""
    used = set()
    lines = []
    for _ in range(n_lines):
        L = rnd.randint(*lengths)
        for _attempt in range(50):
            start = (rnd.randrange(N), rnd.randrange(N))
            if start in used:
                continue
            path = [start]
            while len(path) < L:
                r, c = path[-1]
                steps = [
                    (r + dr, c + dc)
                    for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0))
                    if 0 <= r + dr < N
                    and 0 <= c + dc < N
                    and (r + dr, c + dc) not in used
                    and (r + dr, c + dc) not in path
                ]
                if not steps:
                    break
                path.append(rnd.choice(steps))
            if len(path) == L:
                used.update(path)
                lines.append(path)
                break
        else:
            return None
    return lines


def random_solution(lines, seed):
    m, x = build_model(lines)
    s = solver(LIMIT, reproducible=False, seed=seed, randomize=True, workers=1)
    if s.Solve(m) not in SOLVED:
        return None
    return {k: s.Value(v) for k, v in x.items()}


def minimise(lines, sol, rnd):
    givens = dict(sol)
    order = list(givens)
    rnd.shuffle(order)
    for cell in order:
        trial = {k: v for k, v in givens.items() if k != cell}
        m, x = build_model(lines, trial)
        if not has_second_solution(m, x, sol, LIMIT):
            givens = trial
    return givens


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--candidates", type=int, required=True)
    p.add_argument("--progress", required=True)
    p.add_argument("--best", required=True)
    p.add_argument("--target-branch", type=int, default=50)
    p.add_argument("--target-ms", type=float, default=200)
    p.add_argument("--lines", default="4-6")
    p.add_argument("--len", default="4-9")
    a = p.parse_args()
    n_lines = tuple(map(int, a.lines.split("-")))
    lengths = tuple(map(int, a.len.split("-")))
    rnd = random.Random(a.seed)
    counter = subprocess.Popen(
        ["node", str(ROOT / "examples/_shared/bundle-search-count.mjs"), str(CAP)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )

    def count(doc):
        t = time.perf_counter()
        counter.stdin.write(json.dumps(doc) + "\n")
        counter.stdin.flush()
        r = json.loads(counter.stdout.readline())
        r["ms"] = round((time.perf_counter() - t) * 1000)
        return r

    best = None
    for k in range(a.candidates):
        t0 = time.perf_counter()
        rec = {"k": k, "tries": 0}
        sol = None
        while sol is None and rec["tries"] < 1000:
            rec["tries"] += 1
            lines = random_layout(rnd, rnd.randint(*n_lines), lengths)
            if lines is not None:
                sol = random_solution(lines, rnd.randrange(1 << 30))
        if sol is None:
            rec["skip"] = "no feasible layout in 1000 tries"
        else:
            if True:
                givens = minimise(lines, sol, rnd)
                cat = count(build_link.board_doc(lines, givens, AUTHOR, catalog=True))
                mine = count(build_link.board_doc(lines, givens, AUTHOR))
                rec.update(
                    lens=[len(line) for line in lines],
                    givens=len(givens),
                    catalog=cat,
                    component=mine,
                )
                gen = {
                    "source": f"hunt_index_lines.py --seed {a.seed}, candidate {k}",
                    "grid": rows_of(sol),
                    "clues": sorted([r, c] for r, c in givens),
                    "lines": [[list(cell) for cell in line] for line in lines],
                }
                if best is None or cat.get("branchPoints", 0) > best[0]:
                    best = (cat.get("branchPoints", 0), gen)
                    pathlib.Path(a.best).write_text(json.dumps(gen, indent=1) + "\n")
        rec["s"] = round(time.perf_counter() - t0, 1)
        with pathlib.Path(a.progress).open("a") as f:
            f.write(json.dumps(rec) + "\n")
        c = rec.get("catalog", {})
        if (
            c.get("branchPoints", 0) >= a.target_branch
            and c.get("ms", 0) >= a.target_ms
        ):
            print(f"target met at candidate {k}")
            break
    counter.stdin.close()
    counter.wait()


if __name__ == "__main__":
    main()
