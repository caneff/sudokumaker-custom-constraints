unit(
    suites=[
        "build_link.test.py",
        "component-contract.test.mjs",
        "update-strength.test.mjs",
        "soundness-harness.mjs",
        # The heavy test keeps its group in tests/all.sh; the sandbox changes
        # only where it runs.
        "recovery-probe.test.mjs",
    ],
    js_edges={
        # `// #include ../_shared/chosen-lines.js` and `side-components.js`.
        "main-chosen.js": ["examples/_shared/chosen-lines.js:js", "./side-components.js:js"],
        # `// #include`, which no import shows.
        "HitCountsComponent.js": ["examples/_shared/line-kind.js:js"],
        "HitCountsPairComponent.js": ["examples/_shared/line-kind.js:js"],
        "SideHitMatchingComponent.js": ["examples/_shared/line-kind.js:js"],
        "SideSumComponent.js": ["examples/_shared/line-kind.js:js"],
        "main-global.js": ["examples/_shared/frame-lines.js:js", "./side-components.js:js"],
    },
    # Measured through Pants on 2026-10-13, one core: 12.8 s.
    timeouts={"recovery-probe.test.mjs": 90},
)
