unit(
    suites=[
        "build_link.test.py",
        "end-to-end.test.mjs",
        "update-strength.test.mjs",
        "soundness-harness.mjs",
    ],
    py_edges={
        # Reads the shared component by path: `SHARED_COMPONENT = ../_shared/PairedDiagonalComponent.js`.
        "build_link.py": ["examples/_shared/PairedDiagonalComponent.js:js"],
    },
    js_edges={
        # `// #include ../_shared/paired-diagonal-main.js`, which no import shows.
        "fixture.mjs": ["examples/_shared/paired-diagonal-main.js:js"],
        # Load the shared component by path.
        "soundness-harness.mjs": ["examples/_shared/PairedDiagonalComponent.js:js"],
        "update-strength.test.mjs": ["examples/_shared/PairedDiagonalComponent.js:js"],
    },
)
