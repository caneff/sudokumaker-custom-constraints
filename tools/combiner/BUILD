# The constraint combiner. compose.py reads each plain-grid constraint's main
# code, component and manifest by path, and ringed.py each outside-clue one's
# build_size.py, main code and components, which no import shows. A new
# constraint needs a row in catalog.CATALOG, its check in fit.ON_SUDOKU, a place
# in fit.OUTSIDE or fit.ON_A_RING, and its files here. count-digits-gac's
# takeover constraint is on every board, with no row. An ISOFILL or fillomino base
# is read off its example's build_link.py, and ships main.js, or main-ringed.js
# inside a clue ring.
BASES = {"isofill": "IsofillComponent.js", "fillomino": "FillominoComponent.js"}
ADDONS = {
    "greatest-line": "GreatestLineComponent.js",
    "index-lines": "IndexLinesComponent.js",
    "up-to-n": "UpToNComponent.js",
    "dutch-flatmates": "DutchFlatmatesComponent.js",
    # Their components are shared ones.
    "paired-diagonals": None,
    "house-gac": None,
}
OUTSIDE = {
    "hit-counts": [
        "HitCountsComponent.js",
        "HitCountsPairComponent.js",
        "SideSumComponent.js",
        "SideHitMatchingComponent.js",
    ],
    "numbered-rooms": ["NumberedRoomsComponent.js"],
    "outside-sudoku": ["OutsideSudokuComponent.js"],
    "running-start": ["RunningStartComponent.js", "RunningStartPairComponent.js"],
    "skyscraper": [
        "main-global-one-sided.js",
        "main-chosen-one-sided.js",
        "SkyscraperPairComponent.js",
        "SkyscraperOneSidedComponent.js",
    ],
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
                *(f"examples/{name}/build_link.py:py" for name in BASES),
                *(f"examples/{name}/main.js:js" for name in BASES),
                *(f"examples/{name}/main-ringed.js:js" for name in BASES),
                *(f"examples/{name}/example.toml:data" for name in BASES),
                *(f"examples/{name}/{js}:js" for name, js in BASES.items()),
                # `// #include ../_shared/paired-diagonal-main.js`.
                "examples/_shared/paired-diagonal-main.js:js",
                # The takeover constraint, on every board.
                "examples/count-digits-gac/build_takeover.py:py",
                "examples/count-digits-gac/takeover/main-takeover.js:../js",
                "examples/count-digits-gac/CountDigitsGacComponent.js:js",
                "examples/count-digits-gac/RequiredDigitsGacComponent.js:js",
            ]
        },
        "ringed.py": {
            "dependencies": [
                *(f"examples/{name}/build_size.py:py" for name in OUTSIDE),
                *(f"examples/{name}/main-global.js:js" for name in OUTSIDE),
                *(f"examples/{name}/main-chosen.js:js" for name in OUTSIDE),
                "examples/_shared/RefuseSelectionComponent.js:js",
                *(f"examples/{name}/{js}:js" for name in OUTSIDE for js in OUTSIDE[name]),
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

# The rows no file above brings the manifest of: the test checks that each row's
# source link names an example.
suite(
    "combiner.test.py",
    needs=[
        f"examples/{name}/example.toml:data"
        for name in [
            "hit-counts",
            "numbered-rooms",
            "outside-sudoku",
            "running-start",
            "skyscraper",
            "squishdoku",
        ]
    ]
    # The shipped board whose components a built one must match.
    + ["examples/isofill-skyscraper/PUZZLE_LINK.txt:data"],
)
