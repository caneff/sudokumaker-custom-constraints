# SearchCount's guard on the app's answers, with a stub in place of the Node
# process: an uncapped search that does not find exactly one solution on a
# board CP-SAT proved unique is a component that pruned a true digit, and it
# must fail loudly rather than count as a kept board.

import io
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from search_count import SearchCount


class Stub:
    """A SearchCount whose process answers with `lines`."""

    def __init__(self, lines):
        self.stdin = io.StringIO()
        self.stdout = io.StringIO("".join(line + "\n" for line in lines))
        self.wait_called = False

    def wait(self):
        self.wait_called = True


def counter(answers):
    sc = SearchCount.__new__(SearchCount)
    sc.proc = Stub([json.dumps(a) if not isinstance(a, str) else a for a in answers])
    return sc


def raises(fn, phrase):
    try:
        fn()
    except RuntimeError as e:
        assert phrase in str(e), e
    else:
        raise AssertionError(f"expected a RuntimeError naming {phrase!r}")


if __name__ == "__main__":
    ok = {"branchPoints": 7, "solutions": 1, "capped": False}
    sc = counter([ok])
    assert sc.count({"puzzle": 1}) == ok
    assert json.loads(sc.proc.stdin.getvalue()) == {"puzzle": 1}, "the board is sent"

    # A capped search stopped early: its solution count means nothing.
    capped = {"branchPoints": 9, "solutions": 0, "capped": True}
    assert counter([capped]).count({}) == capped

    # The tripwire: an uncapped search that found none, or another one.
    for solutions in (0, 2):
        bad = {"branchPoints": 3, "solutions": solutions, "capped": False}
        raises(lambda bad=bad: counter([bad]).count({}), f"found {solutions} solutions")

    raises(lambda: counter([{"error": "boom"}]).count({}), "boom")
    raises(lambda: counter([]).count({}), "ended without an answer")

    sc = counter([])
    sc.close()
    assert sc.proc.wait_called
    print("PASS")
