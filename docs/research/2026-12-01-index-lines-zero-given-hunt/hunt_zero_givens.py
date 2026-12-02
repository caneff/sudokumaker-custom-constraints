# Hunt a pure Index Lines 9x9 with NO givens that the app's search branches on
# hard. Grid first, lines second: every line drawn is valid in the chosen grid,
# so every layout is feasible. A CP-SAT cover model picks non-crossing,
# disjoint valid lines with at least --min-cells cells that break every
# alternative solution found so far; each round adds up to 50 new
# alternatives, until the layout is unique. Lines are then dropped greedily
# while the board stays unique. Ranked by the app's branch points
# (examples/_shared/bundle-search-count.mjs) on the shipped component.
#
#   uv run docs/research/2026-12-01-index-lines-zero-given-hunt/hunt_zero_givens.py --seed S --candidates N \
#       --progress FILE --best FILE [--king] [--min-cells 45]

import argparse
import itertools
import json
import pathlib
import random
import subprocess
import sys
import time

ROOT = next(
    d for d in pathlib.Path(__file__).resolve().parents if (d / "justfile").is_file()
)
EX = ROOT / "examples" / "index-lines"
sys.path.insert(0, str(EX))

import build_link
from index_model import N, build_model, rows_of
from sudoku_kit.cpsat import SOLVED, forbid, has_second_solution, solver

LIMIT = 60
CAP = 100000
AUTHOR = "a CP-SAT hunt, zero givens"
MIN_LEN, MAX_LEN = 4, 9
STEPS = ((0, 1), (0, -1), (1, 0), (-1, 0))


def base_grid():
    m, x = build_model([])
    s = solver(LIMIT, workers=1)
    assert s.Solve(m) in SOLVED
    return {k: s.Value(v) for k, v in x.items()}


def random_grid(base, rnd):
    """`base` under a random sudoku symmetry: digit relabelling, band and
    stack order, row order within a band, column order within a stack, and
    an optional transpose. CP-SAT alone returns the same grid for every seed."""
    digs = list(range(1, N + 1))
    rnd.shuffle(digs)
    bands, stacks = rnd.sample(range(3), 3), rnd.sample(range(3), 3)
    rows = [b * 3 + r for b in bands for r in rnd.sample(range(3), 3)]
    cols = [t * 3 + c for t in stacks for c in rnd.sample(range(3), 3)]
    g = {(r, c): digs[base[rows[r], cols[c]] - 1] for r in range(N) for c in range(N)}
    if rnd.random() < 0.5:
        g = {(r, c): g[c, r] for r in range(N) for c in range(N)}
    return g


def diag_squares(path):
    """The 2x2 squares a path's diagonal steps cut across. Two diagonal steps
    in one square cross (disjoint cells leave only the opposite diagonal)."""
    return [
        (min(a[0], b[0]), min(a[1], b[1]))
        for a, b in itertools.pairwise(path)
        if a[0] != b[0] and a[1] != b[1]
    ]


def valid_paths(grid):
    """Every directed orthogonal path whose digits form an index line:
    position i (1-based) holds d_i <= L, and d_{d_i} = i."""
    out = []
    for L in range(MIN_LEN, MAX_LEN + 1):

        def dfs(path, req, L=L):
            i = len(path)  # 1-based position of the last cell
            if i == L:
                out.append(tuple(path))
                return
            r, c = path[-1]
            for dr, dc in STEPS:
                cell = (r + dr, c + dc)
                if not (0 <= cell[0] < N and 0 <= cell[1] < N) or cell in path:
                    continue
                step([*path, cell], req)

        def step(path, req, L=L):
            i = len(path)
            d = grid[path[-1]]
            if d > L:
                return
            if i in req:
                if d != req[i]:
                    return
            elif d < i:
                return
            if d > i:
                if d in req:
                    return
                req = {**req, d: i}
            dfs(path, req)

        for r in range(N):
            for c in range(N):
                step([(r, c)], {})
    return [p for p in out if len(set(diag_squares(p))) == len(diag_squares(p))]


def is_index_line(sol, path):
    d = [sol[cell] for cell in path]
    L = len(d)
    return all(1 <= v <= L for v in d) and all(d[d[i] - 1] == i + 1 for i in range(L))


def second_solution(lines, grid):
    m, x = build_model(lines)
    forbid(m, x, grid)
    s = solver(LIMIT, workers=1)
    st = s.Solve(m)
    if st not in SOLVED:
        if st == 0:  # UNKNOWN
            raise TimeoutError("no verdict")
        return None
    return {k: s.Value(v) for k, v in x.items()}


def alternatives(lines, grid, k, limit=LIMIT):
    """Up to `k` solutions other than `grid` under `lines`, enumerated by one
    CP-SAT search; [] when `grid` is the only one. Raises on a timeout with
    none found."""
    from ortools.sat.python import cp_model

    m, x = build_model(lines)
    forbid(m, x, grid)
    keys = list(x)

    class Grab(cp_model.CpSolverSolutionCallback):
        def __init__(self):
            super().__init__()
            self.found = []

        def on_solution_callback(self):
            self.found.append({c: self.Value(x[c]) for c in keys})
            if len(self.found) >= k:
                self.StopSearch()

    s = solver(limit, workers=1)
    s.parameters.enumerate_all_solutions = True
    g = Grab()
    st = s.Solve(m, g)
    if not g.found and st == cp_model.UNKNOWN:
        raise TimeoutError("no verdict")
    return g.found


def unique(lines, grid):
    m, x = build_model(lines)
    return not has_second_solution(m, x, grid, LIMIT)


def cover_layout(
    grid, paths, rec, seed, min_cells=45, max_rounds=60, limit=20, batch=50, log=None
):
    """Fewest line cells whose lines (no shared cell, no crossing) break
    every alternative solution found so far; add each new alternative as one
    covering constraint until the layout is unique. None when no layout
    covers them all (proved), or on the round cap."""
    from ortools.sat.python import cp_model

    m = cp_model.CpModel()
    sel = [m.NewBoolVar(f"p{i}") for i in range(len(paths))]
    by_cell, by_sq = {}, {}
    for i, p in enumerate(paths):
        for cell in p:
            by_cell.setdefault(cell, []).append(sel[i])
        for sq in diag_squares(p):
            by_sq.setdefault(sq, []).append(sel[i])
    for group in list(by_cell.values()) + list(by_sq.values()):
        if len(group) > 1:
            m.AddAtMostOne(group)
    m.Add(sum(len(p) * v for p, v in zip(paths, sel, strict=True)) >= min_cells)
    for rd in range(max_rounds):
        t0 = time.perf_counter()
        s = solver(limit, reproducible=False, seed=seed + rd, randomize=True, workers=1)
        st = s.Solve(m)
        t1 = time.perf_counter()
        if st == cp_model.INFEASIBLE:
            rec["rounds"] = rd
            rec["skip"] = "no covering layout (proved)"
            return None
        if st not in SOLVED:
            rec["rounds"] = rd
            rec["skip"] = "cover solve timed out"
            return None
        lines = [list(p) for p, v in zip(paths, sel, strict=True) if s.Value(v)]
        others = alternatives(lines, grid, batch)
        if log:
            log(
                f"round {rd}: cover {t1 - t0:.1f}s cells {sum(map(len, lines))} "
                f"lines {len(lines)} status {s.StatusName(st)} | "
                f"{len(others)} alternatives in {time.perf_counter() - t1:.1f}s"
            )
        if not others:
            rec["rounds"] = rd
            return lines
        for other in others:
            m.AddBoolOr(
                [
                    v
                    for p, v in zip(paths, sel, strict=True)
                    if not is_index_line(other, p)
                ]
            )
    rec["rounds"] = max_rounds
    rec["skip"] = "round cap"
    return None


def prune(lines, grid, rnd):
    order = list(range(len(lines)))
    rnd.shuffle(order)
    keep = set(order)
    for i in order:
        trial = [lines[j] for j in sorted(keep - {i})]
        if unique(trial, grid):
            keep.discard(i)
    return [lines[j] for j in sorted(keep)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--candidates", type=int, required=True)
    p.add_argument("--progress", required=True)
    p.add_argument("--best", required=True)
    p.add_argument("--king", action="store_true", help="allow diagonal steps")
    p.add_argument("--min-cells", type=int, default=45)
    a = p.parse_args()
    global STEPS
    if a.king:
        STEPS = (*STEPS, (1, 1), (1, -1), (-1, 1), (-1, -1))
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

    base = base_grid()
    best = -1
    for k in range(a.candidates):
        t0 = time.perf_counter()
        rec = {"k": k}
        grid = random_grid(base, rnd)
        paths = valid_paths(grid)
        rec["paths"] = len(paths)
        lines = cover_layout(grid, paths, rec, rnd.randrange(1 << 30), a.min_cells)
        if lines is not None:
            lines = prune(lines, grid, rnd)
            assert unique(lines, grid)
            mine = count(build_link.board_doc(lines, {}, AUTHOR))
            cat = count(build_link.board_doc(lines, {}, AUTHOR, catalog=True))
            rec.update(lens=[len(x) for x in lines], component=mine, catalog=cat)
            rec.update(grid=rows_of(grid), lines=lines)
            score = mine.get("branchPoints", 0)
            if score > best and mine.get("solutions") == 1:
                best = score
                gen = {
                    "source": f"hunt_zero_givens.py --seed {a.seed}{' --king' if a.king else ''}, candidate {k}",
                    "grid": rows_of(grid),
                    "clues": [],
                    "lines": [[list(c) for c in line] for line in lines],
                }
                pathlib.Path(a.best).write_text(json.dumps(gen, indent=1) + "\n")
        rec["s"] = round(time.perf_counter() - t0, 1)
        with pathlib.Path(a.progress).open("a") as f:
            f.write(json.dumps(rec) + "\n")
    counter.stdin.close()
    counter.wait()


if __name__ == "__main__":
    main()
