# July 247, turn 736: full-browser timing and decisions

[PR #141](https://github.com/kai987/Three-Kingdoms2-King-mainland/pull/141). Base d9b372cb1770a1b4831b97d752c20d25c9c9a756, candidate e527bd3248c3e2f26df1f4ab6170868f7d9b3ec7.

The four inputs are the [public campaign checkpoints used in PR #140](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/b412875d8b646f68370df38da71778994425a21e). The July save is reproducible by advancing the same original twenty-year save 15 turns with the prior reference. Input file hashes are recorded on each run.

Use the archived profile.mjs and decision-hooks.py together with the repository's Playwright install. Each static build was run on each save for five consecutive turns using no-wait Chromium. Build order was main, candidate, candidate, main. Control timings are complete browser commands in a separate, uninstrumented replay. Worker categories use nested timers which subtract instrumented children, including routes from supply and economic plans from views. The aggregate strategicAI, commandRequest, routes and view timers in the raw files overlap the detailed ones. The four category pairs refer to the first turn in the July checkpoint. Instrumented and control timings are separate replays.

Run python3 results.py to compare save and rendered-view hashes and recompute times. The native replay uses tools/campaign-checkpoints/compare_supply_offers.py with each revision on PYTHONPATH and MARCH_CORE_BACKEND=rust, PYTHONHASHSEED=0. reference.jsonl and candidate.jsonl match on turn-end saves, views, RNG, the ordered AI and supply traces and work counts. The initial native cProfile diagnostic is base.txt.
