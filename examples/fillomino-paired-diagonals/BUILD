unit(
    suites=[
        "build_link.test.py",
        "end-to-end.test.mjs",
        "update-strength.test.mjs",
        "soundness-harness.mjs",
    ],
    py_edges={
        # Read by path: the two components the link embeds.
        "build_link.py": [
            "examples/_shared/PairedDiagonalComponent.js:js",
            "examples/fillomino/FillominoComponent.js:js",
        ],
        # Loads fillomino/generate.py by path.
        "board_model.py": ["examples/fillomino/generate.py:py"],
    },
    js_edges={
        # `// #include ../fillomino/main.js` and `../_shared/paired-diagonal-main.js`,
        # which no import shows.
        "fixture.mjs": [
            "examples/fillomino/main.js:js",
            "examples/_shared/paired-diagonal-main.js:js",
        ],
        # Load the shared component by path.
        "soundness-harness.mjs": ["examples/_shared/PairedDiagonalComponent.js:js"],
        "update-strength.test.mjs": ["examples/_shared/PairedDiagonalComponent.js:js"],
    },
)
