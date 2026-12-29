# CI 1.5 · Full workflow measurements

[Candidate 9ef160fa](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/9ef160fac4bd36333705539e51b56043b447dc5f) passed the technical checks and both predeclared 5% median thresholds against [main d44d38f3](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d44d38f352e169ed5a101d9f1b31143ff014e1dd). These are full manual verification runs. No publication or release was requested.

[Protocol](protocol.md) · [First correction](revision.md) · [Measurements](results.json) · [All attempts](usage.csv) · [Queues and critical jobs](diagnostics.json) · [Checkout sizes](checkout.json) · [Export identity](export.json) · [SHA-256](SHA256SUMS)

## Paired results

| Order | Main elapsed | Candidate elapsed | Main runner seconds | Candidate runner seconds |
| --- | ---: | ---: | ---: | ---: |
| AB | [22m45s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52550754866) | [21m44s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52559514697) | 16,778 | 15,428 |
| BA | [23m05s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52567582810) | [19m08s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52563753345) | 15,736 | 15,986 |
| AB | [24m48s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52575611114) | [19m54s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52580250125) | 16,666 | 15,624 |
| Median | 23m05s | **19m54s (−13.79%)** | 16,666 | **15,624 (−6.25%)** |
| Sum | 4,238s | 3,646s | 49,180 | 47,038 |

Elapsed uses workflow creation to completion including queueing. Runner seconds sum the durations of all executed jobs including setup and teardown. Billing can differ. Aggregate usage across three complete pairs fell by 2,142 seconds (4.36%). Pair 2 used 250 more runner-seconds. All three elapsed times improved.

The [initial candidate](52555269388/errors.json) failed on missing terrain inputs and used 14,941 runner-seconds. The [incomplete third control](52572002585/errors.json) lost its Git connection in Rust shard 6 before testing and used 15,777 runner-seconds. Each missing slot was replaced with a fresh complete workflow. Neither partial result enters the medians. All eight attempts used 126,936 runner-seconds in total. These counts exclude earlier calibration workflows.

## What changed

- Group the full asset readers together on each backend, charging their combined weight during placement. Keep execution at individual module granularity. Campaign jobs requiring a complete checkout fell from five to two. All source and asset verification still runs.
- Exclude unused media from the other ten campaign checkouts. The export and resupply jobs omit the archived white portraits. The 14 affected jobs together materialize 26.68 GB of tracked files instead of 41.64 GB, down 35.92% by Git blob size. Git compression, object sharing, generated files and wire traffic are outside this estimate.
- Recalibrate Python, Rust and full browser weights from [three CI 1.4 runs](calibration/) and [PR 162](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52542079556). PR head 9e9d6b06 used the synthetic merge 61760e0f with the same tree as main d44d38f3. All 19 newer modules get their first measurements from that PR. The comparison series contributes no training data.

Median campaign checkout time fell from 921 to 693 summed seconds, and all checkout steps from 1,323 to 1,079. Campaign test execution itself increased 1.21%. Median maximum browser queue time fell from 188 to 22 seconds. Artifact download steps also varied substantially (median 1,299 vs 857 seconds) even though the download mechanism remained unchanged. The small sample and hosted runner variability limit attribution of elapsed savings to individual changes.

## Coverage

All six complete runs passed 38 jobs each with release publication and verification reuse disabled. Both devices each ran all 86 registered browser cases exactly once without retries. All 256 campaign modules and all 2,990 original unittest identities were retained per backend. The same five native-only tests skip on Python and run under Rust. The candidate adds two checkout regressions per backend for 2,992 identities each. The replay matrix, job concurrency, process limits, timeouts, failure diagnostics, parity and publication gates are preserved.

Local checks include [115 CI tests per backend and Playwright discovery](local-final.txt), [19 terrain and default scenario tests per backend](preflight.txt), [90 reduced checkout tests](lean.txt), [four desktop and touch journeys](browser-test.txt), [standard resupply](supply.txt) and [V2.1.1 resupply](supply-v211.txt). Each resupply configuration selects four of six tests. Their combined coverage exercises all six. The intentional changed-checksum fixture in the CI gate suite prints a rejection. Both suites end in OK. Rebuilding the control from full and sparse working trees produced the same 6,127 files, byte count and checked content digest.

## Recompute

Use an archive checkout with the development history available. Run at the repository root with Python 3.13, assertions enabled and Git supporting sparse-checkout check-rules. GIT_EXE can select a recent Git. No Actions access is needed to check the included results.

```bash
set -eo pipefail
p=docs/verification/ci-15
(cd "$p" && shasum -a 256 -c SHA256SUMS)
python3 -B "$p/calibrate.py"
python3 -B "$p/verify_source.py" d44d38f352e169ed5a101d9f1b31143ff014e1dd 9ef160fac4bd36333705539e51b56043b447dc5f | cmp - "$p/checkout.json"
python3 -B "$p/compare.py" | cmp - "$p/results.json"
python3 -B "$p/diagnostics.py" | cmp - "$p/diagnostics.json"
python3 -B "$p/usage.py" | cmp - "$p/usage.csv"
```
Each run directory contains bounded GitHub job and step data. Passing runs also include the plan, timing receipts, test names and skipped identities. [collect.py](collect.py) and [case_ids.py](case_ids.py) document extraction while GitHub artifacts and logs remain available. [sparse.sh](sparse.sh) recreates the checkout tests in fresh worktrees. [local.sh](local.sh) runs local gates with the pinned toolchain and project dependencies installed. For [browser.sh](browser.sh), build the web export and install the pinned Chromium first.
