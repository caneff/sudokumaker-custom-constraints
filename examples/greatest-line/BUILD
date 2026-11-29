unit(
    suites=[
        "build_link.test.py",
        "build_fixtures.test.py",
        "generate.test.py",
        "convert_sudokupad.test.py",
        "line_model.test.py",
        "end-to-end.test.mjs",
        "eight-columns.test.mjs",
        "scattered-groups.test.mjs",
        "greatest-line.test.mjs",
        "required-digits.test.mjs",
        "update-strength.test.mjs",
        "support-cache.test.mjs",
        "search-count.test.mjs",
        "soundness-harness.mjs",
    ],
    py_edges={
        # Starts the app-solver scripts under Node, which no import shows.
        "generate.py": [
            "examples/_shared/bundle-logic.mjs:js",
            "examples/_shared/bundle-search-count.mjs:js",
        ],
    },
)
