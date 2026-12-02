# The constraint combiner. compose.py reads each constraint's main code,
# component and manifest by path, which no import shows; a new constraint in
# fit.SUDOKU adds its three files here.
ADDONS = {
    "greatest-line": "GreatestLineComponent.js",
    "index-lines": "IndexLinesComponent.js",
    "up-to-n": "UpToNComponent.js",
    "dutch-flatmates": "DutchFlatmatesComponent.js",
    # Their components are shared ones.
    "paired-diagonals": None,
    "house-gac": None,
}
python_sources(
    name="py",
    sources=["*.py"],
    overrides={
        "compose.py": {
            "dependencies": [
                *(f"examples/{name}/main.js:js" for name in ADDONS),
                *(f"examples/{name}/example.toml:data" for name in ADDONS),
                *(f"examples/{name}/{js}:js" for name, js in ADDONS.items() if js),
                "examples/_shared/PairedDiagonalComponent.js:js",
                "examples/_shared/HouseGacComponent.js:js",
                # `// #include ../_shared/paired-diagonal-main.js`.
                "examples/_shared/paired-diagonal-main.js:js",
            ]
        },
        "server.py": {"dependencies": [":page"]},
        # search_count.py starts it under Node.
        "combiner.test.py": {
            "dependencies": ["examples/_shared/bundle-search-count.mjs:js"]
        },
    },
)
files(name="page", sources=["page.html"])

# The rows the page lists and does not build: the test checks that each source
# link names an example.
suite(
    "combiner.test.py",
    needs=[
        f"examples/{name}/example.toml:data"
        for name in [
            "fillomino",
            "hit-counts",
            "isofill",
            "numbered-rooms",
            "outside-sudoku",
            "running-start",
            "skyscraper",
            "squishdoku",
        ]
    ],
)
