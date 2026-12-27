# CI 1.2 results

[Validated source](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/67961cf7aaa2649421cae9961304dfb06f789aea) · [Plan](plan.md) · [Raw comparison](results.json)

The [full manual check](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52052997833) finished 2m 30s earlier than the [full PR 158 control](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52028056452). The PR tested merge 0aa6a9f5, whose source tree matches main 3ed4206e. The faster push workflow reused the completed PR and would not be a comparable full control.

| Metric | Control | CI 1.2 | Change |
| --- | ---: | ---: | ---: |
| Workflow elapsed | 24m 29s | 21m 59s | −10.21% |
| Successful job seconds | 17,175 | 16,281 | −5.21% |
| Web build job seconds | 276 | 241 | −12.68% |
| Candidate upload seconds | 54 | 27 | −50.00% |
| Candidate archive bytes | 1,987,265,410 | 2,010,261,234 | +1.16% |
| All artifact download step seconds | 779 | 691 | −11.30% |
| Browser runner seconds | 8,886 | 7,869 | −11.44% |
| Campaign runner seconds | 5,612 | 5,707 | +1.69% |
| Git checkout seconds | 879 | 951 | +8.19% |
| Last campaign job finished after | 18m 26s | 19m 18s | +4.70% |
| Last browser job finished after | 24m 10s | 21m 39s | −10.41% |

This is one hosted comparison. Queue delays, network conditions and CPU performance vary. The workflow includes queueing. Summed job durations include concurrent jobs and do not measure billing. Step totals are subsets of job time. The same jobs ran, 38 passed and six were skipped by workflow conditions. The ten reports covered the same 172 browser executions on the same devices and shards, each once without retries. Both backends kept all 237 modules. Three new tests raised the case count per backend from 2,743 to 2,746.

## What changed

- The stored candidate ZIP retains its digest, exact immutable asset checks and Pages verification. Locally the two default-compression passes took 37.17 and 37.16 seconds. Stored passes took 3.07 and 2.36 seconds and met the 2% size budget. All 4,366 members including the manifest matched the input hashes. The local script uses Python ZIP tools, separate from hosted upload measurements.
- 23 modules had no timing in the earlier schedule. The refreshed per-backend weights use the median of the available measurements in [52012035859](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52012035859), [52014815807](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52014815807) and the control. Older runs inform scheduling only. The sum of the absolute differences between the two workers' reported module times in each shard fell from 1,104.923 to 320.235 seconds. Actual campaign job time still increased. No campaign speedup is inferred from the model.
- The [earlier failed PR run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52025731074) took 20m 30s. A stale passage fingerprint was one of several problems. Replaying 28f0af5d with the new early tests rejected game/map-realms.js in 0.092 seconds locally. The current source passed in 0.094 seconds. These timings exclude checkout. The real CI matrix now depends on both route checks passing. The downstream compiler checks remain.
- The six local preflight tests passed in the reduced input tree. The applicable local suite passed 119 Python tests and two Node suites. Three optional independent-sample tests rejected both the control and the changed tree with “Unreviewed workload: game”. They passed on their pinned historical commit 3e139339. The profile was left frozen. No historical sample replaced a full check.

## Recompute

Run from this repository's evidence branch root with Python 3.11 or later and assertions enabled. The numbered folders contain public run and selected step timestamps and, for successful runs, the original browser aggregate and twelve campaign timing receipts. The collection helper uses the actual tested merge SHA for PR artifact names. The three inputs to forecast.py include trials from earlier inventories. Its scheduling replay is diagnostic and includes the control in training.

```sh
d=docs/verification/ci-12
(cd "$d" && shasum -a 256 -c SHA256SUMS)
python3 -B "$d/compare.py" 52052997833 | diff -u "$d/results.json" -
python3 -B "$d/forecast.py" | diff -u tools/ci/campaign-durations.json -
python3 -B "$d/replay_routes.py"
```

Results arrays give control, candidate and percentage change. Per-backend test counts have just two values. The route replay needs the historical commits present locally. To repeat the local ZIP study from the same source and identity, run the following in a disposable copy. Elapsed times and archive bytes depend on the machine and packaging tool.

```sh
d=docs/verification/ci-12
npm ci --prefix tools/web-runtime --ignore-scripts
GITHUB_SHA=3ed4206ef54522dbb6400c36e742983555fed857 MARCH_CORE_BACKEND=python python3 -B game/build_web.py --output build/ci12/web
python3 -B "$d/pack.py" build/ci12/web
python3 -B "$d/verify_zip.py" build/ci12/web
```
