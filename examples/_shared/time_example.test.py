# time_example.py: the offline seams — candidate resolution, the loud-fail
# behavior for a missing PUZZLE_LINK.txt, and run()'s own orchestration with
# the browser call faked out (app_timing_fake.fake_solve: app_timing's
# app_solve adapter, the only thing in run() that needs the app). The row builder, verdicts and rep aggregation are
# app_timing.test.py's. Fake medians only; no live
# browser. The CLI's real run against numbered-rooms is a manual check,
# not here — see docs/real-app-timing.md.
#
#   uv run examples/_shared/time_example.test.py

import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))

import app_timing
from app_timing_fake import fake_solve
from manifest import load_manifest
from minify import minify_file, minify_js
from sudoku_kit.link_codec import decode_puzzle, encode_link
from time_example import (
    build_candidate_doc,
    find_component_file,
    resolve_backend_file,
    run,
)

# The fixtures carry no build_link.py: `just time` swaps the candidate in
# in-process (link_swap.swap_build) and reads no builder, so an example
# without one still times.
WIDGET_MANIFEST = 'timed_component = "WidgetComponent"\n'


def _widget_doc(backend_code, component_code):
    """A minimal decode_puzzle()-shaped doc: one constraint ("Widget Lines")
    with a code backend and one component, real enough to round-trip through
    encode_link/decode_puzzle and link_swap.swap_build.

    It carries a 4x4 board too -- one ring clue, one interior given, one
    entered interior digit -- because the timing driver turns a link into a
    searchable link before timing it (searchable_link.py), and a doc with no
    `cells` never reaches that step.
    """
    cells = [{} for _ in range(16)]
    cells[1] = {"value": 3}  # a ring clue: kept by `empty`, cleared by `strip`
    cells[5] = {"value": 1, "given": True}  # an interior given: always kept
    cells[6] = {"value": 4}  # an entered interior digit: always cleared
    return {
        "puzzle": {
            "width": 4,
            "height": 4,
            "cells": cells,
            "constraints": [
                {
                    "definition": {
                        "name": "Widget Lines",
                        "backend": {"type": "code", "code": backend_code},
                        "components": [
                            {
                                "type": "code",
                                "name": "WidgetComponent",
                                "code": component_code,
                            }
                        ],
                    }
                }
            ],
        }
    }


def _git_commit_all(example_dir):
    """Commit every file in example_dir as its own tiny repo -- resolve_backend_file
    reads a backend file's *last-committed* content (git HEAD), so a fixture
    needs real git history: a plain temp file has none, and a working-tree
    edit made after this call is exactly what a test then exercises."""
    subprocess.run(["git", "init", "-q"], cwd=example_dir, check=True)
    subprocess.run(["git", "add", "-A"], cwd=example_dir, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.email=t@t",
            "-c",
            "user.name=t",
            "commit",
            "-q",
            "-m",
            "init",
        ],
        cwd=example_dir,
        check=True,
    )


def _point_origin_at_head(repo_dir, symbolic=True):
    """Give a fixture repo the default-branch ref a real clone has:
    origin/main at the current HEAD, and origin/HEAD naming it (left out when
    symbolic is False: a remote added by hand has none). Commits made after
    this call are the branch's own, past the base revision."""
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    subprocess.run(
        ["git", "update-ref", "refs/remotes/origin/main", head],
        cwd=repo_dir,
        check=True,
    )
    if not symbolic:
        return
    subprocess.run(
        [
            "git",
            "symbolic-ref",
            "refs/remotes/origin/HEAD",
            "refs/remotes/origin/main",
        ],
        cwd=repo_dir,
        check=True,
    )


def base_doc_of(example_dir):
    """The working-tree PUZZLE_LINK.txt, decoded: the doc run() reads."""
    return decode_puzzle((example_dir / "PUZZLE_LINK.txt").read_text().strip())


def _make_widget_example(
    example_dir, backend_src, component_src, backend_file="main.js", extra_files=None
):
    """A working example_dir for build_candidate_doc: PUZZLE_LINK.txt built
    from _widget_doc's minified backend/component, an example.toml naming
    WidgetComponent, a WidgetComponent.js source file, and backend_file
    ("main.js" or "main-global.js") holding the backend source. extra_files
    adds further committed files -- the other lane's file, for the
    local/global duality cases. Everything is committed, so a caller's
    later edit is a real working-tree change against git HEAD."""
    example_dir.mkdir()
    base_doc = _widget_doc(minify_js(backend_src), minify_js(component_src))
    (example_dir / "PUZZLE_LINK.txt").write_text(encode_link(base_doc) + "\n")
    (example_dir / "example.toml").write_text(WIDGET_MANIFEST)
    (example_dir / "WidgetComponent.js").write_text(component_src)
    (example_dir / backend_file).write_text(backend_src)
    for name, content in (extra_files or {}).items():
        (example_dir / name).write_text(content)
    _git_commit_all(example_dir)
    return base_doc


def _doc(names):
    """A minimal decode_puzzle()-shaped doc registering the given component
    names on one constraint."""
    return {
        "puzzle": {
            "constraints": [
                {
                    "definition": {
                        "components": [{"name": n, "code": f"// {n}\n"} for n in names]
                    }
                }
            ]
        }
    }


if __name__ == "__main__":
    # missing PUZZLE_LINK.txt raises naming the file. Exact-message check,
    # not a substring: decode_puzzle() on a missing file also raises
    # FileNotFoundError mentioning the path, so a substring check would still
    # pass with the driver's own guard deleted -- a hollow witness.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "no-baseline"
        example_dir.mkdir()
        try:
            run(example_dir)
            raise AssertionError("expected a missing-PUZZLE_LINK.txt failure")
        except FileNotFoundError as e:
            assert str(e) == f"missing {example_dir / 'PUZZLE_LINK.txt'}"

    # board= names a different board file; the default PUZZLE_LINK.txt is not
    # consulted -- the missing-file error names the requested board, not the
    # default
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "other-board"
        example_dir.mkdir()
        (example_dir / "PUZZLE_LINK.txt").write_text("stub\n")  # present, but unused
        try:
            run(example_dir, board="PUZZLE_LINK_timing.txt")
            raise AssertionError("expected a missing-timing-board failure")
        except FileNotFoundError as e:
            assert str(e) == f"missing {example_dir / 'PUZZLE_LINK_timing.txt'}"

    # find_component_file: which working-tree file the timing loop follows.
    # Each case is (name, example.toml text, component files on disk, the
    # registered names, the --component override, and what comes back: a file
    # name, or the exception type it must raise).
    #   declared: the manifest's timed_component wins over another matching
    #     file beside it
    #   declared-not-first: the manifest's name wins even when it is not the
    #     first registered one
    #   declared-missing-file: loud, even with another registered file there
    #   declared-unregistered: loud
    #   overridden: --component beats the manifest (skyscraper's local board
    #     runs the one-sided component while the manifest names the two-clue
    #     DP)
    #   override-unregistered, override-missing-file: the same checks as the
    #     declared name
    DECLARED = 'timed_component = "WidgetComponent"\n'
    PAIR = ["WidgetComponent", "WidgetPairComponent"]
    CASES = [
        ("declared", DECLARED, PAIR, PAIR, None, "WidgetComponent.js"),
        (
            "declared-not-first",
            'timed_component = "WidgetPairComponent"\n',
            PAIR,
            PAIR,
            None,
            "WidgetPairComponent.js",
        ),
        (
            "declared-missing-file",
            DECLARED,
            ["WidgetPairComponent"],
            PAIR,
            None,
            FileNotFoundError,
        ),
        (
            "declared-unregistered",
            'timed_component = "GadgetComponent"\n',
            ["GadgetComponent"],
            ["WidgetComponent"],
            None,
            ValueError,
        ),
        (
            "overridden",
            DECLARED,
            PAIR,
            PAIR,
            "WidgetPairComponent",
            "WidgetPairComponent.js",
        ),
        (
            "override-unregistered",
            DECLARED,
            ["GadgetComponent"],
            ["WidgetComponent"],
            "GadgetComponent",
            ValueError,
        ),
        (
            "override-missing-file",
            DECLARED,
            [],
            ["WidgetComponent"],
            "WidgetComponent",
            FileNotFoundError,
        ),
    ]
    for name, manifest_text, files, registered, component, want in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            example_dir = pathlib.Path(tmp) / name
            example_dir.mkdir()
            (example_dir / "example.toml").write_text(manifest_text)
            for f in files:
                (example_dir / f"{f}.js").write_text(f"// {f}\n")
            doc = _doc(registered)
            if isinstance(want, str):
                got = find_component_file(example_dir, doc, component=component)
                assert got == example_dir / want, (name, got)
                continue
            try:
                find_component_file(example_dir, doc, component=component)
                raise AssertionError(f"{name}: expected {want.__name__}")
            except want:
                pass

    # a component whose file lives in _shared/ is followed there, not demanded
    # beside the example
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "_shared").mkdir()
        (root / "_shared" / "WidgetComponent.js").write_text("// shared\n")
        example_dir = root / "widget"
        example_dir.mkdir()
        (example_dir / "example.toml").write_text(DECLARED)
        got = find_component_file(example_dir, _doc(["WidgetComponent"]))
        assert got == root / "_shared" / "WidgetComponent.js", got

    # every real example resolves its timed component from its manifest: the
    # name is registered on its shipped link, and its working-tree file exists.
    # A boardless example ships no link to time.
    examples = HERE.parent
    for example_dir in sorted(examples.iterdir()):
        if not example_dir.is_dir() or example_dir.name == "_shared":
            continue
        if load_manifest(example_dir).boardless:
            continue
        # a houses-only example registers no component of its own: nothing to follow
        if load_manifest(example_dir).houses_only:
            continue
        doc = decode_puzzle((example_dir / "PUZZLE_LINK.txt").read_text().strip())
        got = find_component_file(example_dir, doc)
        assert got.is_file(), (example_dir.name, got)

    # build_candidate_doc's byte-equal decision must cover the
    # constraint's backend, not only registered component code: a --component
    # swap alone (skyscraper/hit-counts/running-start's build_link.py) never
    # touches the backend, so the working-tree one is overlaid. Assertions read
    # the written candidate_link, the file `just time` actually probes and
    # times, not a value the function merely returns internally.

    # main.js-only change, component untouched -> not byte-equal, and the
    # written candidate carries the working-tree backend, not the committed one
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "backend-changed"
        base_doc = _make_widget_example(
            example_dir, "console.log('old')\n", "function update(){return 1}\n"
        )
        candidate_link = pathlib.Path(tmp) / "candidate.txt"
        component_file = example_dir / "WidgetComponent.js"
        (example_dir / "main.js").write_text("console.log('new')\n")
        byte_equal = build_candidate_doc(
            example_dir, component_file, candidate_link, base_doc
        )
        assert not byte_equal, "a main.js-only change must not read byte-equal"
        candidate_doc = decode_puzzle(candidate_link.read_text().strip())
        got_backend = candidate_doc["puzzle"]["constraints"][0]["definition"][
            "backend"
        ]["code"]
        assert "new" in got_backend and "old" not in got_backend

    # truly byte-equal working tree (backend and component both match what
    # is already committed) -> byte_equal stays True
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "unchanged"
        base_doc = _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        candidate_link = pathlib.Path(tmp) / "candidate.txt"
        component_file = example_dir / "WidgetComponent.js"
        byte_equal = build_candidate_doc(
            example_dir, component_file, candidate_link, base_doc
        )
        assert byte_equal, "an unchanged working tree must still read byte-equal"

    # component-only change, backend unchanged -> not byte-equal, backend
    # stays the committed one
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "component-changed"
        base_doc = _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        candidate_link = pathlib.Path(tmp) / "candidate.txt"
        component_file = example_dir / "WidgetComponent.js"
        component_file.write_text("function update(){return 2}\n")
        byte_equal = build_candidate_doc(
            example_dir, component_file, candidate_link, base_doc
        )
        assert not byte_equal, "a component-only change must not read byte-equal"
        candidate_doc = decode_puzzle(candidate_link.read_text().strip())
        got_backend = candidate_doc["puzzle"]["constraints"][0]["definition"][
            "backend"
        ]["code"]
        assert "same" in got_backend

    # local/global duality (docs/example-layout.md): a board whose committed
    # backend is main-global.js, with an untouched main.js sitting alongside
    # it (the file the board does NOT ship) -- editing the unused lane must
    # not register as a change. Always overlaying main.js would silently swap
    # in the wrong lane here.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "global-lane-untouched"
        base_doc = _make_widget_example(
            example_dir,
            "console.log('global backend')\n",
            "function update(){return 1}\n",
            backend_file="main-global.js",
            extra_files={"main.js": "console.log('local backend, unused')\n"},
        )
        candidate_link = pathlib.Path(tmp) / "candidate.txt"
        component_file = example_dir / "WidgetComponent.js"
        (example_dir / "main.js").write_text("console.log('edited, but not shipped')\n")
        byte_equal = build_candidate_doc(
            example_dir, component_file, candidate_link, base_doc
        )
        assert byte_equal, (
            "editing the lane the board does not ship must not register as a change"
        )

    # same duality fixture, but the lane the board DOES ship (main-global.js)
    # is the one edited -> detected, and the written candidate carries it
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "global-lane-changed"
        base_doc = _make_widget_example(
            example_dir,
            "console.log('global backend')\n",
            "function update(){return 1}\n",
            backend_file="main-global.js",
            extra_files={"main.js": "console.log('local backend, unused')\n"},
        )
        candidate_link = pathlib.Path(tmp) / "candidate.txt"
        component_file = example_dir / "WidgetComponent.js"
        (example_dir / "main-global.js").write_text(
            "console.log('changed global backend')\n"
        )
        byte_equal = build_candidate_doc(
            example_dir, component_file, candidate_link, base_doc
        )
        assert not byte_equal, "editing the shipped lane must register as a change"
        candidate_doc = decode_puzzle(candidate_link.read_text().strip())
        got_backend = candidate_doc["puzzle"]["constraints"][0]["definition"][
            "backend"
        ]["code"]
        assert "changed" in got_backend

    # neither backend file's committed content matches the committed link's
    # backend -> loud ValueError, never a silent guess
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "mismatched-backend"
        example_dir.mkdir()
        base_doc = _widget_doc(
            "SOMETHING NEITHER FILE HAS",
            minify_js("function update(){return 1}\n"),
        )
        (example_dir / "PUZZLE_LINK.txt").write_text(encode_link(base_doc) + "\n")
        (example_dir / "example.toml").write_text(WIDGET_MANIFEST)
        (example_dir / "WidgetComponent.js").write_text("function update(){return 1}\n")
        (example_dir / "main.js").write_text("console.log('does not match')\n")
        _git_commit_all(example_dir)
        candidate_link = pathlib.Path(tmp) / "candidate.txt"
        component_file = example_dir / "WidgetComponent.js"
        try:
            build_candidate_doc(example_dir, component_file, candidate_link, base_doc)
            raise AssertionError("expected a no-backend-match failure")
        except ValueError:
            pass

    # a backend file added to the working tree but never committed cannot have
    # built a committed link. It is named as exactly that, rather than dying on
    # a FileNotFoundError pointing at the temp HEAD checkout.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "untracked-backend"
        example_dir.mkdir()
        base_doc = _widget_doc(
            "SOMETHING NEITHER FILE HAS",
            minify_js("function update(){return 1}\n"),
        )
        (example_dir / "PUZZLE_LINK.txt").write_text(encode_link(base_doc) + "\n")
        (example_dir / "example.toml").write_text(WIDGET_MANIFEST)
        (example_dir / "WidgetComponent.js").write_text("function update(){return 1}\n")
        (example_dir / "main.js").write_text("console.log('does not match')\n")
        _git_commit_all(example_dir)
        (example_dir / "main-global.js").write_text("console.log('brand new')\n")
        try:
            resolve_backend_file(example_dir, base_doc, "Widget Lines")
            raise AssertionError("expected a no-backend-match failure")
        except ValueError as e:
            assert "main-global.js is in the working tree but not at HEAD" in str(e), (
                str(e)
            )

    # a backend built from an `// #include`: resolve_backend_file's ground
    # truth is HEAD all the way down, includes included. Editing the included
    # file in the working tree must not change what it resolves, or touching
    # examples/_shared/frame-lines.js aborts `just time` on every frame
    # example.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "included-backend"
        example_dir.mkdir()
        (example_dir / "seg.js").write_text("function seg(){return 'committed'}\n")
        (example_dir / "main.js").write_text("// #include seg.js\nconsole.log(seg())\n")
        base_doc = _widget_doc(
            minify_file(example_dir / "main.js"),
            minify_js("function update(){return 1}\n"),
        )
        (example_dir / "PUZZLE_LINK.txt").write_text(encode_link(base_doc) + "\n")
        (example_dir / "example.toml").write_text(WIDGET_MANIFEST)
        (example_dir / "WidgetComponent.js").write_text("function update(){return 1}\n")
        _git_commit_all(example_dir)
        (example_dir / "seg.js").write_text("function seg(){return 'edited'}\n")
        assert (
            resolve_backend_file(example_dir, base_doc, "Widget Lines")
            == example_dir / "main.js"
        ), "an edited include must not change which backend file HEAD resolves to"

    # a backend declared in examples/_shared/ rather than per-example
    # (house-gac.js): a board that opts into it can still ship its own
    # main.js and main-global.js for an unrelated constraint -- real
    # hit-counts does, for its "Hit Counts" backend, alongside the shared
    # "House GAC" one -- so resolve_backend_file must add SHARED_BACKEND_FILES
    # as a further candidate, not only fall back to it when BACKEND_FILES
    # turns up nothing.
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        example_dir = root / "hit-counts"
        example_dir.mkdir()
        shared_dir = root / "_shared"
        shared_dir.mkdir()
        (shared_dir / "house-gac.js").write_text("function update(){return 'gac'}\n")
        (example_dir / "main.js").write_text("console.log('hit counts local lane')\n")
        (example_dir / "main-global.js").write_text(
            "console.log('hit counts global lane')\n"
        )
        _git_commit_all(root)
        base_doc = _widget_doc(
            minify_file(shared_dir / "house-gac.js"),
            minify_js("function update(){return 1}\n"),
        )
        base_doc["puzzle"]["constraints"][0]["definition"]["name"] = "House GAC"
        assert (
            resolve_backend_file(example_dir, base_doc, "House GAC")
            == shared_dir / "house-gac.js"
        ), (
            "the shared _shared/house-gac.js backend must resolve even when "
            "the example ships its own main.js and main-global.js for a "
            "different constraint"
        )

        # no candidate matches at all -> the error names every file it
        # checked, house-gac.js included
        no_match_doc = _widget_doc(
            "SOMETHING NONE OF THEM HAVE",
            minify_js("function update(){return 1}\n"),
        )
        no_match_doc["puzzle"]["constraints"][0]["definition"]["name"] = "House GAC"
        try:
            resolve_backend_file(example_dir, no_match_doc, "House GAC")
            raise AssertionError("expected a no-backend-match failure")
        except ValueError as e:
            assert "house-gac.js" in str(e), str(e)

    # resolve_backend_file's three non-file answers. A constraint with no code
    # backend has nothing to resolve: None. A backend with no main.js,
    # main-global.js or _shared/house-gac.js on disk: None. Two files that both
    # minify to the committed backend are ambiguous and raise, naming both --
    # a silent guess would time the wrong backend variant.
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        no_backend_dir = root / "no-backend"
        no_backend_dir.mkdir()
        (no_backend_dir / "main.js").write_text("console.log('x')\n")
        no_backend_doc = _widget_doc("unused", minify_js("function update(){}\n"))
        del no_backend_doc["puzzle"]["constraints"][0]["definition"]["backend"]
        assert (
            resolve_backend_file(no_backend_dir, no_backend_doc, "Widget Lines") is None
        ), "a constraint with no code backend must resolve to None"

        no_file_dir = root / "no-file"
        no_file_dir.mkdir()
        shipped = _widget_doc(
            minify_js("console.log('shipped')\n"), minify_js("function update(){}\n")
        )
        assert resolve_backend_file(no_file_dir, shipped, "Widget Lines") is None, (
            "a backend with no candidate file on disk must resolve to None"
        )

        twin_dir = root / "twin-lanes"
        twin_dir.mkdir()
        (twin_dir / "main.js").write_text("console.log('shipped')\n")
        (twin_dir / "main-global.js").write_text("console.log('shipped')\n")
        _git_commit_all(twin_dir)
        try:
            resolve_backend_file(twin_dir, shipped, "Widget Lines")
            raise AssertionError("expected a more-than-one-match failure")
        except ValueError as e:
            assert "more than one backend file matches" in str(e), str(e)
            assert "main.js, main-global.js" in str(e), str(e)

    # run()'s success path, with the one live-app call faked out.
    # `fake_solve` records how it was called, so these cases assert on the
    # driver arguments run() derives (which link, ring-clues, after-logical)
    # as well as on the rows it builds from the medians it gets back.
    R = app_timing.REPS
    B, C = "baseline_searchable.txt", "candidate_searchable.txt"

    def interleaved(after_logical):
        """The call order the protocol demands in one mode: one rep of each
        variant per round, the lead alternating, never a variant's block."""
        out = []
        for rnd in range(R):
            order = (B, C) if rnd % 2 == 0 else (C, B)
            out += [(name, False, after_logical) for name in order]
        return out

    # a component edit that halves the solve time: two rows (cold, then
    # after-logical), both PASS, and the two-row rule ships it
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "faster"
        _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        (example_dir / "WidgetComponent.js").write_text("function update(){return 2}\n")
        with fake_solve({B: [1000] * R + [800] * R, C: [500] * R + [400] * R}) as calls:
            rows, ship = run(example_dir)
        assert [r[1] for r in rows] == ["PASS", "PASS"]
        assert ship == "SHIP"
        assert "| widget-faster |" not in rows[0][0]
        assert rows[0][0].endswith("| 1000ms | 500ms | 0.50 | PASS |")
        assert "faster after-logical" in rows[1][0], "the second row is the logical one"
        # baseline and candidate are timed against separate links, cold first
        # then after-logical, neither run asks for the ring, and the reps are
        # interleaved round by round: one rep of each variant per
        # round, the lead alternating, never one variant's reps as a block
        assert calls == interleaved(False) + interleaved(True)
        assert calls[:4] == [
            (B, False, False),
            (C, False, False),
            (C, False, False),
            (B, False, False),
        ], "round 2 leads with the candidate"

    # a slower candidate: 1.0x on the cold row is inside 1.1x but never
    # reaches 0.9x, so the two-row rule refuses it
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "slower"
        _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        (example_dir / "WidgetComponent.js").write_text("function update(){return 2}\n")
        with fake_solve({B: [1000] * R + [1000] * R, C: [1000] * R + [1500] * R}):
            rows, ship = run(example_dir)
        assert [r[1] for r in rows] == ["FAIL", "FAIL"]
        assert ship == "NO SHIP"

    # Machine load (#387) reaches run()'s rows: one busy rep of the cold
    # candidate flags the cold row's verdict cell, the verdict word unchanged,
    # and the after-logical row, whose reps were all quiet, stays unflagged.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "busy"
        _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        (example_dir / "WidgetComponent.js").write_text("function update(){return 2}\n")
        hot = {
            "loads": [{"before": 27.7, "after": 3.0}],
            "busy": True,
            "loadThreshold": 16,
        }
        with fake_solve(
            {
                B: [1000] * R + [800] * R,
                C: [500, (500, hot), 500] + [400] * R,
            }
        ):
            rows, ship = run(example_dir)
        assert rows[0][1] == "PASS"
        assert rows[0][0].endswith("| PASS (BUSY load 27.7 > 16) |"), rows[0][0]
        assert rows[1][0].endswith("| PASS |"), rows[1][0]

        # Busy reps on both modes: the note survives on both rows of a
        # candidate run, and the ship verdict still reads both ratios (spec
        # #953: the note is built into the row, never patched onto it).
        with fake_solve(
            {
                B: [1000] * R + [(800, hot)] + [800] * (R - 1),
                C: [(500, hot)] + [500] * (R - 1) + [400] * R,
            }
        ):
            rows, ship = run(example_dir)
        for row, verdict in rows:
            assert verdict == "PASS", rows
            assert row.endswith("| PASS (BUSY load 27.7 > 16) |"), row
        assert ship == "SHIP"

    # The same for a baseline-only run (byte-equal code): one path builds its
    # rows too, so the note is on both and there is no ship verdict.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "busy-baseline"
        _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        with fake_solve({B: [(1000, hot)] + [1000] * (R - 1) + [(900, hot)] * R}):
            rows, ship = run(example_dir)
        for row, verdict in rows:
            assert verdict == "BASELINE", rows
            assert row.endswith("| BASELINE (BUSY load 27.7 > 16) |"), row
        assert ship is None

    # a houses-only example has no component to swap: its rows are the
    # baseline alone, built from its committed link, with no candidate and no
    # ship verdict
    def houses_example(tmp, main_js="console.log('houses')\n"):
        example_dir = pathlib.Path(tmp) / "houses"
        example_dir.mkdir()
        base_doc = _widget_doc(minify_js(main_js), "")
        (example_dir / "PUZZLE_LINK.txt").write_text(encode_link(base_doc) + "\n")
        (example_dir / "example.toml").write_text("houses_only = true\n")
        (example_dir / "main.js").write_text("console.log('houses')\n")
        return example_dir

    with tempfile.TemporaryDirectory() as tmp:
        example_dir = houses_example(tmp)
        with fake_solve({B: [0] * R + [0] * R}) as calls:
            rows, ship = run(example_dir)
        assert [r[1] for r in rows] == ["BASELINE", "BASELINE"], rows
        assert ship is None
        assert rows[0][0].endswith("| 0ms | — | — | BASELINE |"), rows[0][0]
        assert calls == [(B, False, False)] * R + [(B, False, True)] * R

        # --component names a component the example does not have: refused
        try:
            with fake_solve({B: [0] * R * 2}):
                run(example_dir, component="WidgetComponent")
        except ValueError as e:
            assert "houses_only" in str(e) and "--component" in str(e), e
        else:
            raise AssertionError("--component was ignored for a houses-only example")

    # a main.js edited since the link was built would be timed as the old
    # code: refused, naming the rebuild
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = houses_example(tmp)
        (example_dir / "main.js").write_text("console.log('edited')\n")
        try:
            with fake_solve({B: [0] * R * 2}):
                run(example_dir)
        except ValueError as e:
            assert "main.js" in str(e) and "build_link.py" in str(e), e
        else:
            raise AssertionError("a stale link was timed as the working-tree code")

    # a byte-equal working tree has no candidate to judge: baseline-only rows
    # and no verdict, and the driver is never asked to time a candidate link
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "unchanged"
        _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        with fake_solve({B: [1000] * R + [900] * R}) as calls:
            rows, ship = run(example_dir)
        assert [r[1] for r in rows] == ["BASELINE", "BASELINE"]
        assert ship is None, "nothing to judge means no ship verdict"
        assert [c[0] for c in calls] == [B] * (2 * R)

    # A link regenerated against edited code is not a baseline: the link that
    # was the baseline is gone from this tree. Every link the run times comes
    # from the working tree, so timing it would time the change against itself
    # -- two searchable links carrying the same new code, a ratio near 1, and a
    # paste-ready verdict for a change nobody measured. Refuse instead, and
    # name the link, because the message otherwise blames the backend files.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "regenerated-link"
        example_dir.mkdir()
        (example_dir / "seg.js").write_text("function seg(){return 'committed'}\n")
        (example_dir / "main.js").write_text("// #include seg.js\nconsole.log(seg())\n")
        component_src = "function update(){return 1}\n"
        base_doc = _widget_doc(
            minify_file(example_dir / "main.js"), minify_js(component_src)
        )
        (example_dir / "PUZZLE_LINK.txt").write_text(encode_link(base_doc) + "\n")
        (example_dir / "example.toml").write_text(WIDGET_MANIFEST)
        (example_dir / "WidgetComponent.js").write_text(component_src)
        _git_commit_all(example_dir)
        (example_dir / "seg.js").write_text("function seg(){return 'edited'}\n")
        regenerated = _widget_doc(
            minify_file(example_dir / "main.js"), minify_js(component_src)
        )
        (example_dir / "PUZZLE_LINK.txt").write_text(encode_link(regenerated) + "\n")
        with fake_solve({B: [1], C: [1]}) as calls:
            try:
                run(example_dir)
            except ValueError as e:
                message = str(e)
            else:
                raise AssertionError("a regenerated link must be refused, not timed")
        # The message names the link, not just the backend files: a builder who
        # has just regenerated one would otherwise go looking at the wrong file.
        assert "PUZZLE_LINK" in message, message
        assert not calls, "a refused run must not time anything"

    # A branch that commits an edit to main.js, link untouched (#1033): HEAD's
    # main.js no longer built the link, but the base revision's (the merge
    # base with origin/HEAD) did. That base file is the baseline, and the
    # working tree's copy of the same file is swapped into the candidate, so
    # the run prints both rows and a verdict instead of refusing.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "branch-backend"
        _make_widget_example(
            example_dir, "console.log('base')\n", "function update(){return 1}\n"
        )
        _point_origin_at_head(example_dir)
        (example_dir / "main.js").write_text("console.log('branch')\n")
        _git_commit_all(example_dir)
        assert (
            resolve_backend_file(example_dir, base_doc_of(example_dir), "Widget Lines")
            == example_dir / "main.js"
        ), "the base revision's main.js built the link"
        with fake_solve({B: [1000] * R + [800] * R, C: [500] * R + [400] * R}) as calls:
            rows, ship = run(example_dir)
        assert [r[1] for r in rows] == ["PASS", "PASS"], rows
        assert ship == "SHIP"
        assert calls == interleaved(False) + interleaved(True)

        candidate_link = pathlib.Path(tmp) / "candidate.txt"
        build_candidate_doc(
            example_dir,
            example_dir / "WidgetComponent.js",
            candidate_link,
            base_doc_of(example_dir),
        )
        got_backend = decode_puzzle(candidate_link.read_text().strip())["puzzle"][
            "constraints"
        ][0]["definition"]["backend"]["code"]
        assert "branch" in got_backend and "base" not in got_backend, got_backend

    # The refusal it was written for stands: a link rebuilt against code that
    # neither HEAD nor the base revision holds has no baseline anywhere.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "branch-regenerated"
        _make_widget_example(
            example_dir, "console.log('base')\n", "function update(){return 1}\n"
        )
        _point_origin_at_head(example_dir)
        (example_dir / "main.js").write_text("console.log('branch')\n")
        _git_commit_all(example_dir)
        (example_dir / "main.js").write_text("console.log('working')\n")
        rebuilt = _widget_doc(
            minify_js("console.log('working')\n"),
            minify_js("function update(){return 1}\n"),
        )
        (example_dir / "PUZZLE_LINK.txt").write_text(encode_link(rebuilt) + "\n")
        with fake_solve({B: [1], C: [1]}) as calls:
            try:
                run(example_dir)
            except ValueError as e:
                assert "no backend file" in str(e), str(e)
            else:
                raise AssertionError("a link with no baseline must be refused")
        assert not calls, "a refused run must not time anything"

    # A clone whose remote was added by hand has origin/main and no
    # origin/HEAD: the merge base is taken against origin/main instead.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "no-origin-head"
        _make_widget_example(
            example_dir, "console.log('base')\n", "function update(){return 1}\n"
        )
        _point_origin_at_head(example_dir, symbolic=False)
        (example_dir / "main.js").write_text("console.log('branch')\n")
        _git_commit_all(example_dir)
        assert (
            resolve_backend_file(example_dir, base_doc_of(example_dir), "Widget Lines")
            == example_dir / "main.js"
        ), "origin/main stands in for a missing origin/HEAD"

    # With no default-branch ref at all, the refusal says which commits it
    # read and why no merge base was among them, rather than blaming a
    # regenerated link alone.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "no-origin"
        _make_widget_example(
            example_dir, "console.log('base')\n", "function update(){return 1}\n"
        )
        (example_dir / "main.js").write_text("console.log('branch')\n")
        _git_commit_all(example_dir)
        try:
            resolve_backend_file(example_dir, base_doc_of(example_dir), "Widget Lines")
            raise AssertionError("expected a no-backend-match failure")
        except ValueError as e:
            assert (
                "at HEAD (no origin/HEAD or origin/main to take a merge base with)"
                in str(e)
            ), str(e)

    # A repo with no commit has no HEAD to read a backend at: refused by name.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "no-commit"
        example_dir.mkdir()
        (example_dir / "main.js").write_text("console.log('x')\n")
        subprocess.run(["git", "init", "-q"], cwd=example_dir, check=True)
        shipped = _widget_doc(
            minify_js("console.log('x')\n"), minify_js("function update(){}\n")
        )
        try:
            resolve_backend_file(example_dir, shipped, "Widget Lines")
            raise AssertionError("expected a HEAD-is-not-a-commit failure")
        except ValueError as e:
            assert "HEAD is not a commit" in str(e), str(e)

    # HEAD is read before the merge base: when each holds a different file
    # that built the link's backend, HEAD's wins.
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "head-first"
        _make_widget_example(
            example_dir,
            "console.log('shipped')\n",
            "function update(){return 1}\n",
            extra_files={"main-global.js": "console.log('global')\n"},
        )
        _point_origin_at_head(example_dir)
        (example_dir / "main.js").write_text("console.log('moved on')\n")
        (example_dir / "main-global.js").write_text("console.log('shipped')\n")
        _git_commit_all(example_dir)
        assert (
            resolve_backend_file(example_dir, base_doc_of(example_dir), "Widget Lines")
            == example_dir / "main-global.js"
        ), "HEAD's match must win over the merge base's"

    # ring_clues reaches the driver, and board= names the row's board label
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "ringed"
        base_doc = _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        (example_dir / "PUZZLE_LINK_alt.txt").write_text(encode_link(base_doc) + "\n")
        _git_commit_all(example_dir)
        with fake_solve({B: [1000] * R + [900] * R}) as calls:
            rows, _ship = run(example_dir, ring_clues=True, board="PUZZLE_LINK_alt.txt")
        assert all(ring for _name, ring, _al in calls), (
            "ring_clues must reach the driver"
        )
        assert "ringed (PUZZLE_LINK_alt.txt)" in rows[0][0]

    # the median is taken over each variant's own reps, the app-solve.mjs way
    # (the upper middle of the sorted reps): a noisy round does not move it
    with tempfile.TemporaryDirectory() as tmp:
        example_dir = pathlib.Path(tmp) / "noisy"
        _make_widget_example(
            example_dir, "console.log('same')\n", "function update(){return 1}\n"
        )
        (example_dir / "WidgetComponent.js").write_text("function update(){return 2}\n")
        with fake_solve(
            {
                B: [900, 3000, 1000, 100, 100, 100],
                C: [400, 500, 9000, 100, 100, 100],
            }
        ):
            rows, _ship = run(example_dir)
        assert "| 1000ms | 500ms | 0.50 |" in rows[0][0], rows[0][0]
