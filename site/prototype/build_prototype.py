"""PROTOTYPE, throwaway: build combiner.html from the site pages and the template documents.

Usage: python3 build_prototype.py <template-json-dir> <house-gac-json> <out.html>
Reads ../index.html and ../timing.html for names, rules, sources and boards.
"""

import json
import re
import sys
from pathlib import Path

here = Path(__file__).parent
tpl_dir, gac_file, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
index = (here.parent / "index.html").read_text()
timing = (here.parent / "timing.html").read_text()

# What the agent's survey found per example: shape, sizes the builders make, digits.
META = {
    "greatest-line": ("plain", "9x9", "1-9"),
    "index-lines": ("plain", "9x9", "1-9"),
    "paired-diagonals": ("plain", "9x9", "1-9"),
    "up-to-n": ("plain", "4x4, 6x6, 9x9", "1-9"),
    "dutch-flatmates": ("plain", "9x9", "1-9"),
    "numbered-rooms": ("ring", "4x4, 6x6, 9x9", "1-9"),
    "skyscraper": ("ring", "4x4, 6x6, 9x9, 10x10", "1-9"),
    "outside-sudoku": ("ring", "4x4, 6x6, 9x9", "1-9"),
    "running-start": ("ring", "4x4, 6x6, 9x9", "1-9"),
    "hit-counts": ("ring", "4x4, 6x6, 9x9", "ring 0-9"),
    "fillomino": ("region", "7x5, 12x12", "1-29"),
    "isofill": ("region", "9x9, 10x10", "0-9"),
    "squishdoku": ("region", "7x7", "1-9"),
}

timing_rows = {}
last = None
for name, label, href, note in re.findall(
    r'<tr><th scope="row">(.*?)</th><td>(.*?)</td><td><a href="([^"]+)">.*?</a></td><td>(.*?)</td></tr>',
    timing,
):
    last = name or last
    timing_rows.setdefault(last, []).append(
        {"label": label, "href": href, "note": note}
    )

rows = []
for card in re.findall(r'<section class="card">.*?</section>', index, re.S):
    name = re.search(r"<h2>(.*?)</h2>", card).group(1)
    rule = re.sub(r"<[^>]+>", "", re.search(r"<p>(.*?)</p>", card, re.S).group(1))
    src = re.search(r'href="(https://github.com[^"]+/examples/([^"]+))"', card)
    key = src.group(2)
    tpl_links = re.findall(
        r'<a class="install start" href="([^"]+)"|<a href="(https://sudokumaker.app/p/[^"]+)">Start embedded',
        card,
    )
    shape, sizes, digits = META[key]
    f = tpl_dir / f"{key}.json"
    rows.append(
        {
            "key": key,
            "name": name,
            "rule": rule,
            "source": src.group(1),
            "shape": shape,
            "sizes": sizes,
            "digits": digits,
            "template": [a or b for a, b in tpl_links],
            "doc": json.loads(f.read_text()) if f.exists() else None,
            "timing": timing_rows.get(name, []),
        }
    )

gac_plain = next(
    c
    for c in json.loads(gac_file.read_text())["puzzle"]["constraints"]
    if (c.get("definition") or {}).get("name") == "House GAC (standalone)"
)
data = {
    "rows": rows,
    "gacPlain": gac_plain,
    "gacTiming": timing_rows.get("House GAC", []),
}

html = (
    (here / "combiner.src.html").read_text().replace("/*DATA*/null", json.dumps(data))
)
out.write_text(html)
print(len(rows), "rows,", len(html) // 1024, "KB")
