# Stage 5.6 · Economic planning and resource dependencies

**Keep A on the development branch.** B reduced the number of rows entering forecast preparation by 81.0% and produced exactly the same decisions. All four matched-load single-turn medians improved, but only one of the 40 matched blocks qualified for quiet-host analysis. That pair was a window starting at turn 736. There were zero quiet restore pairs. The predeclared comparison required at least four quiet restore pairs and two quiet windows per checkpoint with both orders represented. The screen therefore stopped before July confirmation and the 100-command memory trial.

July's matched-load single-turn median moved from 1,420.2 to 1,403.2 ms, a 1.20% improvement with three wins in six pairs. Its mean and P95 fell by 46.6 ms and 33.0 ms. Even these descriptive results fall short of the 1,350 ms ceiling, 1.25% minimum gain and 75% paired win rate. The stage goal of 1,200 ms and the overall sub-second target remain open. The five-turn median starting in July improved by 2.59%. No matched checkpoint median regressed. Estimates under load do not establish a quiet-host speedup.

For turns 1, 181 and 721, B won all six matched restore pairs at each checkpoint. July still has 1,910 supply evaluations. Repricing fewer city rows leaves that work intact. This study does not attribute the remaining July cost to any one component.

## Change and work avoided

An AI phase can ask for a city's budget repeatedly through strategic planning, domestic work, relief and transport recovery. The [candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/bb22752ca26b0330525bfc3e007dc68cbaad3519) stores one priced row and one forecast per city during that phase. It retains the existing recovery scheduler's shorter-lived memo. It checks the city's finances, troops, payroll, available buyers, market, threat, frontier status, moving supplies, development, date, earned income and climate factors on wider reads. It validates the forecast against that price, reserves, held resources and dated receipts. Conditional or risky cargo details come from the live ledger on each read. Failed orders clear the shared prices, including a partial purchase followed by a failed dispatch. Plan callers get independent copies.

The [six tests](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/20d81fb816475a0b25546ca73c7f07768780547a/tests/test_remake_economic_dependencies.py) cover staff transfers, market stock, wages, production, the calendar, weather, holds, pre-meal receipts, delivery risk, partial purchases, mutable results, caller estimates and phase cleanup. Planning still sees previous orders. No rule, AI scoring, search limit, RNG or save format changes.

| Work across 20 commands | A | B |
|---|---:|---:|
| Faction plans | 1,345 | 1,345 |
| Cities visited in those plans | 45,272 | 45,272 |
| Rows submitted to forecast preparation | 34,310 | 6,504 |
| Monthly income calls in the native probe | 79,025 | 23,148 |
| Emergency market quotes in the native probe | 28,440 | 4,841 |
| Absence scans in the native probe | 2,690 | 1,345 |

July turn 736 alone kept 78 plans covering 2,964 city entries. Rows sent to forecast preparation fell from 1,660 to 314. A lower-level numerical cache could already satisfy some rows. These counts measure work at the Python preparation boundary. Signatures, live resource checks, ledger scans and copying still cost time. The [native profiles](benchmarks/observer-economy-dependencies/raw/) were collected separately from timing. Their inclusive times overlap and include profiler overhead.

## Exact checks

- A and B matched the archived browser control on four five-turn sequences. All 2,100 ordered action entries, RNG states and draw counts, save and full view checksums, 669 supply pages, 6,946 offer evaluations and 735 groups with 2,357 fresh offers agreed. July 736 kept all 1,910 evaluations.
- Every candidate plan agreed with both the baseline digest at that decision and a fresh calculation on the same live state with phase storage and caller memos disabled. The [plan receipts](benchmarks/observer-economy-dependencies/shadow.json) include 1,374 held commitment observations, counting repeated reads.
- Both builds matched the archived 720-turn continuation and 180-turn opening through all 27 reloads. Desktop and emulated touch checks covered normal responses, missing staff data, stale catalogs, unknown response versions and restart.
- The [local run](benchmarks/observer-economy-dependencies/local-B.txt) covered 267 tests per backend with four Python skips and no Rust skips, 47 evidence tests, 18 Rust tests, formatting, the reproducible WASM build and 24,689 reference vectors. The local suites targeted affected modules. Full verification ran through GitHub Actions.

## Timing method

A is the development branch at [b04c3cd9](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/b04c3cd9ad89a9bcd7fe7671b163d310c9d0264e). Both builds use the same simulation baseline and browser assets. The newer cloud changes on main were outside this comparison. See the [frozen protocol](benchmarks/observer-economy-dependencies/protocol.md) and [export hashes](benchmarks/observer-economy-dependencies/exports.json).

Each measurement covers the complete Chromium observer command through UI update, excluding startup, save restoration, profiling and post-checks. Builds ran serially on the same Mac in alternating order. We checked every completed command, including attempts rejected on telemetry. The matched sample takes the first pair that met the load limits per block. The quiet subset also checks stricter CPU idle and load requirements for both launches and sessions. The first-attempt table shows the impact of matching. The tables overlap. Negative changes mean lower latency. Windows pool the five consecutive command times per session. P95 uses nearest rank.

94 completed browser sessions, 354 commands including excluded attempts. Each restore session has three samples. Each window contains five consecutive turns.

### Screen

All 40 blocks matched. Seven pairs needed a retry. Of 354 timed commands, 304 contributed to the matched tables. For the 40 matched sessions per build, the median CPU idle fractions were 23.28% for A and 23.58% for B. Median peak load was 9.79 for A and 10.08 for B. On each build only three preflights met the quiet start criteria and twelve sessions met the quiet session criteria. One complete pair passed both.

**Matched host load**

| Mode | Turn | n per build | Median A → B (ms) | B vs A | Mean A → B (ms) | P95 A → B (ms) | Max A → B (ms) | Faster blocks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| restore | 736 | 18 | 1,420.2 → 1,403.2 | -1.20% | 1,444.0 → 1,397.4 | 1,588.7 → 1,555.7 | 1,588.7 → 1,555.7 | 3/6 |
| restore | 721 | 18 | 1,391.7 → 1,295.8 | -6.89% | 1,399.5 → 1,350.0 | 1,613.2 → 1,583.9 | 1,613.2 → 1,583.9 | 6/6 |
| restore | 181 | 18 | 940.4 → 883.1 | -6.09% | 945.8 → 880.8 | 1,033.3 → 965.2 | 1,033.3 → 965.2 | 6/6 |
| restore | 1 | 18 | 817.5 → 777.9 | -4.84% | 840.7 → 805.6 | 954.8 → 940.7 | 954.8 → 940.7 | 6/6 |
| window | 736 | 20 | 1,315.2 → 1,281.1 | -2.59% | 1,363.4 → 1,311.2 | 1,495.0 → 1,450.2 | 1,604.6 → 1,464.9 | 3/4 |
| window | 721 | 20 | 1,406.5 → 1,341.6 | -4.62% | 1,431.9 → 1,370.4 | 1,587.1 → 1,540.2 | 1,636.9 → 1,551.9 | 4/4 |
| window | 181 | 20 | 991.9 → 958.8 | -3.33% | 998.8 → 952.6 | 1,044.7 → 1,004.4 | 1,062.9 → 1,012.8 | 4/4 |
| window | 1 | 20 | 711.4 → 679.2 | -4.53% | 714.7 → 678.4 | 899.9 → 863.7 | 945.0 → 881.9 | 4/4 |

**Quiet subset**

| Mode | Turn | n per build | Median A → B (ms) | B vs A | Mean A → B (ms) | P95 A → B (ms) | Max A → B (ms) | Faster blocks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| window | 736 | 5 | 1,308.5 → 1,281.7 | -2.05% | 1,352.3 → 1,296.5 | 1,492.3 → 1,423.6 | 1,492.3 → 1,423.6 | 1/1 |

**First attempts**

| Mode | Turn | n per build | Median A → B (ms) | B vs A | Mean A → B (ms) | P95 A → B (ms) | Max A → B (ms) | Faster blocks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| restore | 736 | 18 | 1,449.7 → 1,388.0 | -4.26% | 1,455.8 → 1,400.9 | 1,631.8 → 1,562.6 | 1,631.8 → 1,562.6 | 4/6 |
| restore | 721 | 18 | 1,391.7 → 1,327.8 | -4.59% | 1,402.2 → 1,359.8 | 1,613.2 → 1,583.9 | 1,613.2 → 1,583.9 | 5/6 |
| restore | 181 | 18 | 940.4 → 890.2 | -5.33% | 951.2 → 896.5 | 1,033.3 → 1,015.1 | 1,033.3 → 1,015.1 | 5/6 |
| restore | 1 | 18 | 817.5 → 777.9 | -4.84% | 840.7 → 805.6 | 954.8 → 940.7 | 954.8 → 940.7 | 6/6 |
| window | 736 | 20 | 1,315.2 → 1,281.1 | -2.59% | 1,363.4 → 1,311.2 | 1,495.0 → 1,450.2 | 1,604.6 → 1,464.9 | 3/4 |
| window | 721 | 20 | 1,406.5 → 1,341.6 | -4.62% | 1,431.9 → 1,370.4 | 1,587.1 → 1,540.2 | 1,636.9 → 1,551.9 | 4/4 |
| window | 181 | 20 | 991.9 → 958.8 | -3.33% | 998.8 → 952.6 | 1,044.7 → 1,004.4 | 1,062.9 → 1,012.8 | 4/4 |
| window | 1 | 20 | 714.5 → 665.6 | -6.84% | 727.1 → 672.5 | 951.8 → 861.0 | 957.2 → 863.7 | 4/4 |

## Delivery and independent checks

The [first workflow](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49128250246) failed the Python test inventory before executing the 12 campaign shards. The [correction](benchmarks/observer-economy-dependencies/inventory.json) added exactly one registration in tools/ci/test-groups.json. The engine, tests, browser artifacts and benchmark inputs are unchanged by that correction. The candidate run below is a fresh full workflow on the corrected revision.

| Revision | Commit | Full workflow | Passed | Skipped |
|---|---|---|---:|---:|
| Candidate | [20d81fb8](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/20d81fb816475a0b25546ca73c7f07768780547a) | [Run 49129832377](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49129832377) | 34 | 3 |
| Retained runtime | [5c3723b1](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/5c3723b1fef5311a8913fd56b4d80d7c5715e35d) | [Run 49131798031](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49131798031) | 34 | 3 |

Full mode skipped the docs-only, offline-only and scoped-test jobs. Individual job links are in the [candidate CI record](benchmarks/observer-economy-dependencies/ci-B.json) and the [retained CI record](benchmarks/observer-economy-dependencies/ci-final.json).

The [retained build](benchmarks/observer-economy-dependencies/retained.json) matched A across all 5,137 exported files except for the two records containing build identity. Candidate implementation and tests remain available at the linked revision. The final evidence commit adds only reporting and receipts. No PR or Pages deployment.

[Reproduce and verify](benchmarks/observer-economy-dependencies/REPRODUCE.md) · [Exact comparison](benchmarks/observer-economy-dependencies/parity.json) · [Timing and telemetry](benchmarks/observer-economy-dependencies/results.json) · [Raw sessions](benchmarks/observer-economy-dependencies/raw/sessions.jsonl) · [SHA-256](benchmarks/observer-economy-dependencies/SHA256SUMS)
