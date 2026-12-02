unit(
    suites=[
        "backends.test.mjs",
        "build_clued.test.py",
        "build_link.test.py",
        "build_size.test.py",
        "soundness-harness.mjs",
        "update-strength.test.mjs",
        "verify.test.py",
    ],
    js_edges={
        # `// #include ../_shared/chosen-lines.js`.
        "main-chosen.js": ["examples/_shared/chosen-lines.js:js"],
        # `// #include ../_shared/frame-lines.js` and `window-length.js`.
        "main-global.js": [
            "examples/_shared/frame-lines.js:js",
            "./window-length.js:js",
        ],
    },
)
