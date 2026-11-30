# The app's own search, counted, from Python: one Node process
# (bundle-search-count.mjs) kept open for a whole run, one board document in per
# line, one JSON answer out. The generators of the paired diagonal examples use
# it as the keep test: a board the app cannot finish is dropped, never given
# extra givens.

import json
import pathlib
import subprocess


class SearchCount:
    """A board past `cap` branch points is stopped there and answered
    `capped`."""

    def __init__(self, cap):
        self.proc = subprocess.Popen(
            [
                "node",
                str(
                    pathlib.Path(__file__).resolve().parent / "bundle-search-count.mjs"
                ),
                str(cap),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

    def count(self, doc):
        """{'branchPoints', 'solutions', 'capped'} for the puzzle document."""
        self.proc.stdin.write(json.dumps(doc) + "\n")
        self.proc.stdin.flush()
        answer = self.proc.stdout.readline()
        if not answer:
            raise RuntimeError("bundle-search-count.mjs ended without an answer")
        result = json.loads(answer)
        if "error" in result:
            raise RuntimeError(f"the app's solver rejected a board: {result['error']}")
        # A board CP-SAT proved unique has one solution; an uncapped search
        # that finds another count means the component pruned a true digit.
        if not result["capped"] and result["solutions"] != 1:
            raise RuntimeError(
                f"the app's search found {result['solutions']} solutions on a unique board"
            )
        return result

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()
