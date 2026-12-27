# CI 1.3 | Full workflow validation

**Passed both 5% thresholds.** The [candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/357598437531932c35561658fd6a303d3679cdc3) cut median elapsed time by 93 seconds and median runner time by 854 seconds against the [CI 1.2 control](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/022aac8b60ace8cbc43a5783c0887edc22bbf4d4). All three complete pairs improved both measures. This archive is independent of the development branch. No deployment or PR is part of this experiment.

[Protocol](protocol.md) · [Results](results.json) · [All attempts](usage.csv) · [Checksums](SHA256SUMS)

## Matched runs

Both arms used the same full Web campaign checks workflow with manual verification, force_full enabled, spot_only disabled, and no result reuse. Arms ran sequentially in AB, BA, AB order. Each cell links to the original GitHub workflow. Runner time is the sum of started-to-completed job seconds including setup and teardown. Elapsed time includes queues. GitHub billing can differ.

| Pair | Control elapsed | Candidate elapsed | Control runner seconds | Candidate runner seconds |
|---|---:|---:|---:|---:|
| 1 | [20m37s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52080840951) | [19m06s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52083135956) | 16,187 | 14,890 |
| 2 | [18m53s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52087313024) | [17m44s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52085255147) | 15,596 | 14,739 |
| 3 | [23m53s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52089500889) | [19m04s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52092209648) | 15,550 | 14,742 |
| **Median** | **20m37s** | **19m04s** | **15,596** | **14,742** |

| Metric in seconds | Control median | Candidate median | Change |
|---|---:|---:|---:|
| Elapsed | 1,237 | 1,144 | −7.52% |
| Runner time | 15,596 | 14,742 | −5.48% |
| All browser jobs | 7,835 | 7,405 | −5.49% |
| All campaign jobs | 5,332 | 4,970 | −6.79% |
| Browser test steps | 7,021 | 6,588 | −6.17% |
| Campaign test steps | 4,731 | 4,374 | −7.55% |
| Checkout steps | 692 | 707 | +2.17% |
| Artifact download steps | 755 | 700 | −7.28% |

The three control runs used 47,333 runner seconds and the candidates 44,371, saving 2,962 seconds in total. The absolute stretch goals of 1,050 elapsed seconds, 13,800 runner seconds, 7,320 browser seconds and 4,500 campaign seconds remain unmet. Checkout varied widely and its overall median rose. The combined results do not establish a speedup for every individual change. With three pairs, hosting and queue variance matter, especially the long browser tail on the third control. All successful matched observations remain in the results.

## Scope and coverage

- Each full workflow passed 38 jobs on attempt one with six identical conditional skips. Job identities match, including source checks, native and WASM, resupply and the cross-year replay matrix with its parity gate.
- The ten browser jobs cover 86 unchanged cases each on desktop and touch Chromium. Exactly 172 executions, one passing attempt apiece. The four two-worker jobs and one serial job per device, traces, screenshots, videos, timeout and retry settings remain intact. Full discovery lists the assigned shard once per job, reducing 50 Playwright listing calls to ten. The complete local audit is still available. The final gate verifies actual results for every device and case.
- All 237 registered campaign modules ran once per backend across six shards, two workers each. Each backend moved from 2,746 to 2,748 cases. Additional tests check fixture isolation, half-open image bounds and snapshot freshness. The third test is a Node check. Checkout coverage now guards the thumbnail inputs as well as the complete portrait manifest. The eight unrelated shards omit white source images.
- [Three older full samples](weights.py) calibrated placement. No measured pair trained the weights. The hosting sample compares complete workflows on fixed source trees, with every successful full observation after correction included.

## Attempts outside the matched comparison

[Unmatched runs](unmatched.tsv) cost 92,568 runner seconds, separately from the 91,704 in the six matched workflows. These costs include successful controls whose pairs did not complete. All 12 runs together used 184,272 job seconds. No partial retries entered the medians.

- [First control](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52066332683) passed. [Initial candidate](52068537128/failure.txt) omitted white portrait inputs from the thumbnail tests. The corrected revision restores those inputs. A [local rerun](local-python2.txt) passed all 538 tests in that shard.
- [Control desktop siege timeout](52070580952/failure.txt) at 240 seconds. The control and test budget remained fixed.
- [Another control](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52072746287) passed. [Candidate checkout](52074971812/failure.txt) timed out before the Python test step.
- [Control touch layout](52078440272/failure.txt) timed out waiting for the docked state. Both control timeouts are still potential reliability issues. The matched sample measures successful full workflows only.

## Local checks and limits

The targeted [Python](local-python.txt), [Node, shard and Rust](local-node-rust.txt) checks and [six local desktop and touch journeys](local-browser.txt) passed. These local checks were run in stages. The hosted matched runs verify the exact final candidate. Local sharding also checked the five selected boot cases per device across three scoped bins. In the [save transfer probe](transfer.json) the median over 12 alternating samples per method was 122.12 ms for object transfer and 23.02 ms for JSON text. It uses the deployment fixture in a controlled Response and compares every decoded field. It measures only the protocol transfer.

The [control](portraits-control.txt) and [optimized probe](portraits-optimized.txt) ran 30 local portrait tests before adding the new boundary regression. Time went from 201.06 to 120.05 seconds. An intermediate inclusive bound failed a manifest check. The corrected half-open bound is tested against the original scan. The terrain receipt also initially failed because the validator source hash changed. The regenerated [receipt](terrain.txt) changed only that hash. Rendered terrain bytes matched. Local web output against the earlier 3ed4206e build matched on 4,364 files and differed only in the two build identity manifests.

## Recompute

In the archive branch checkout, run the following with Python 3.11 or newer and assertions enabled. Each run directory holds a sanitized workflow and job record. Passing runs include the full selection plan, browser report and 12 campaign timing reports. The historical training folders contain browser reports only.

```sh
d=docs/verification/ci-13
(cd "$d" && shasum -a 256 -c SHA256SUMS)
python3 -B "$d/compare.py" | diff -u "$d/results.json" -
python3 -B "$d/usage.py" | diff -u "$d/usage.csv" -
python3 -B "$d/weights.py" | diff -u tools/browser-tests/full-case-durations.json -
```

The optional [collector](collect.py) accepts workflow IDs and refreshes a copy of these records through gh while artifacts remain available. The [local reproduction commands](local.sh) assume the pinned runtime, Playwright, Chromium and Rust toolchain are installed. Run the local probes from the project root with `node "$d/transfer.cjs"` and `MARCH_CORE_BACKEND=python python3 -B "$d/probe.py"`. For the control probe use the same script from outside the control checkout.
