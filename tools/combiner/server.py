# The constraint combiner (spec #1067): a local page where Chris picks a base,
# ticks constraints, and opens one empty board carrying them in SudokuMaker.
#
#   just combiner        (or: uv run tools/combiner/server.py)
#
# It listens on localhost only, on a free port, opens the page in Chrome's
# personal profile and runs until the terminal closes or Ctrl-C. It serves the
# page at `/` and answers the build request at `POST /build` (compose.answer):
# 200 with a doc or the refusals, 400 for a body that is no build request, 500
# for a fault of its own. The page builds the link itself; nothing is sent to
# SudokuMaker.

import dataclasses
import json
import pathlib
import subprocess
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from compose import CATALOG, BadRequest, answer

PAGE = pathlib.Path(__file__).resolve().parent / "page.html"
CHROME = "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
# The personal profile, caneff's; a bare open lands in the last one used.
CHROME_PROFILE = "--profile-directory=Default"


def page():
    """page.html with the catalog in it. `</` is escaped so no rule text can
    close the script it sits in."""
    catalog = json.dumps([dataclasses.asdict(entry) for entry in CATALOG])
    html = PAGE.read_text()
    assert html.count("/*CATALOG*/[]") == 1, "page.html has no one catalog slot"
    return html.replace("/*CATALOG*/[]", catalog.replace("</", "<\\/"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self._send(200, "text/html; charset=utf-8", page())

    def do_POST(self):
        if self.path != "/build":
            self.send_error(404)
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            status, reply = 200, answer(json.loads(body))
        except (BadRequest, json.JSONDecodeError, UnicodeDecodeError) as e:
            status, reply = 400, {"error": str(e)}
        except Exception as e:
            # A fault of the combiner's own: the page shows it, and the terminal
            # has the traceback.
            traceback.print_exc()
            reason = f"the combiner failed ({type(e).__name__}: {e}); see its terminal"
            status, reply = 500, {"error": reason}
        self._send(status, "application/json", json.dumps(reply))

    def _send(self, status, content_type, text):
        data = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_request(self, code="-", size="-"):
        """Quiet: the page sends one request per change."""


def make_server():
    """The server on a free localhost port, not yet serving."""
    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


def open_in_chrome(url):
    try:
        subprocess.Popen(
            [CHROME, CHROME_PROFILE, url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as e:
        print(
            f"could not start Chrome ({e}); open the address by hand", file=sys.stderr
        )


def main():
    server = make_server()
    url = f"http://localhost:{server.server_address[1]}/"
    print(
        f"Constraint combiner: {url}  (Ctrl-C or close the terminal to stop)",
        flush=True,
    )
    open_in_chrome(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
