# CI 1.1 · Workload and checkout verification

[Validated source](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/abd236204cec4eaca9eaef3703a5064c20e54a48) · [Measurement plan](plan.md) · [Local checks](local-validation.md) · [Recomputed results](results.json) · [All attempts](attempts.json)

The final completed run took 20m 55s, a reduction of 5m 21s from the full manual control. Total job execution time fell by 596 seconds. These figures compare individual hosted runs. Machine speed, network conditions and queueing varied. The ten browser jobs together consumed 176 more seconds.

| Full workflow | Wall time | Runner seconds | Outcome |
| --- | ---: | ---: | --- |
| [Control on the original tree](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51986724174) | 26m 16s | 16,581 | Same tree as 21ac4434 |
| [Updated weights, 4 groups per device](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51999249026) | 29m 58s | 15,943 | Checks passed, elapsed time increased |
| [Single-worker adjustment, 4 groups per device](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52003120258) | 30m 13s | 16,278 | Checks passed, elapsed time increased |
| [5 groups per device, first attempt](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52006980817) | 32m 15s | 17,650 | Cancelled after [Rust shard 1](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52006980817/job/160800824317) timed out in Git checkout. Gate rejected the incomplete run. |
| [5 groups, fresh full run of the same commit](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52012035859) | 20m 55s | 15,985 | 38 passed, 6 conditional skips |
| [Secondary scheduled control](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52009260543) | 24m 37s | 16,231 | Unchanged main, different workflow event |

The four validation attempts consumed 65,856 runner-seconds in aggregate, including the interrupted checkout. There was one complete measurement of the five-group layout. No earlier job was spliced into the successful run. The scheduled comparison is secondary and shows 15.03% less elapsed time and 1.52% less runner use. A repeatable speedup across all loads remains unproven.

## Full manual control versus completed candidate

| Measurement in seconds | Control | Candidate | Change |
| --- | ---: | ---: | ---: |
| Workflow creation to completion | 1,576 | 1,255 | −20.37% |
| Sum of job execution times | 16,581 | 15,985 | −3.59% |
| Browser job execution | 8,058 | 8,234 | +2.18% |
| Campaign rule job execution | 5,867 | 5,046 | −13.99% |
| Sum of Git checkout steps | 1,503 | 1,093 | −27.28% |
| Longest browser execution step | 1,176 | 948 | −19.39% |
| Longest browser job queue | 53 | 88 | +35 s |

All times are derived from GitHub timestamps. The workflow duration includes queueing. Runner time sums job intervals including checkout, tests and artifact transfer. Overlapping intervals count separately. Checkout is a subset of job time. These figures do not represent billed minutes.

Each device retained the same 86 IDs and titles, all passing once. The final gate requires ten full reports and six scoped reports. Full campaign coverage retained the same 231 modules on each backend, including the same worker assignments and registry hash. The additional two CI checks bring the total to 2,663 per backend. All original job outcomes were required plus the two new browser jobs. The concurrency allowance across the three full matrices remains 18.

## Offline reproduction

From this directory on the evidence branch, use Python 3.11 or later with assertions enabled. The checkout-size check also needs the repository history and Git. Each comparison array holds control, candidate and percentage change except test counts, which are pairs.

```sh
set -e
shasum -a 256 -c SHA256SUMS
python3 -B weights.py
python3 -B compare.py 51999249026 | diff -u first-results.json -
python3 -B compare.py 52003120258 | diff -u second-results.json -
python3 -B compare.py 52012035859 | diff -u results.json -
python3 -B compare.py 52012035859 52009260543 | diff -u vs-scheduled.json -
python3 -B attempts.py | diff -u attempts.json -
python3 -B checkouts.py | diff -u checkout-sizes.json -
```

Numbered directories contain public job and step timestamps, the original browser aggregate and campaign timing receipts when available. The interrupted run has only job data. The two older calibration summaries are in weights/. The optional collect.py script can fetch the published records by run ID using GitHub CLI while the original artifacts remain available. It is unnecessary for offline comparison.
