# Stage 5.3 · Batched supply evaluation

Use the clean export of 43cb4163aa3b4833597bda072db7386123c2a29e on codex/observer-compute-kernels. Its tree outside documentation matches released main 99fcb7fe85ff42c923fa13a13cb8e755cbe6e925. The four saved inputs are pinned in ../observer-negative-lane-optimization/identity.json. Require the Stage 5.2 candidate receipts for both builds.

## Scope

Profile fresh supply batches, separating one and two source groups from wider ones. Use only inputs visible before pricing. Keep the small group path, all candidates, channel-specific rules, ordered rejections and alternatives. No special handling for particular saves, dates, outcomes or factions. Limit temporary data to its read-only scope. Recheck live costs, personnel, permissions and resource commitments after each order or failure. Prefer a shared computation within the worker. Require profiling evidence for any new Rust/WASM boundary and include transfer and construction costs.

Use work counts and differential tests during development. Freeze one integrated candidate before full-turn timing. Compare all four checkpoints, 20 browser commands, 2,100 ordered actions, 669 supply pages and 6,946 offers. Require identical RNG states and draw counts, saves and browser views. Recheck 720 continued and 180 opening turns with 27 reloads, desktop and emulated touch recovery, both backends, Rust, WASM and full development CI.

## Decision

Keep the Stage 5.2 retention criteria. Aim for 1,250 ms or less on July 736 and report the separate distance to one second. Use the same Chromium 156.0.8078.4 and static assets. Use the complete uninstrumented browser command through UI update. Exclude input restore, startup and hashing. Never time alongside other local tests or profiling. Record host load. Keep all observations and stop at the first failed retention stage. No outcome-dependent resampling.

Measure two balanced five-command blocks and 12 independent restores per build per checkpoint in AB BA BA AB order, three restores per session. July must win at least three of four session pairs, reduce the median by at least 1.25% to at most 1,350 ms, and lower mean and nearest-rank P95. If the July screen passes, repeat July in eight fresh pairs using the prior confirmation order, requiring six wins, the same timing criteria and maximum no more than 110% of control. Allow no other median regression beyond max(25 ms, 3%) in restores or windows. Report all changes including tails. If latency qualifies, compare 100 consecutive commands per build with three compact reloads, a scenario switch and return. Require peak command RSS at most 110% of control and Pyodide high water at most 120%.

Keep the accepted runtime if the candidate fails. Preserve the runnable revision, measurements and reproduction instructions. Push only to the development branch. No private saves, PR, release or deployment.
