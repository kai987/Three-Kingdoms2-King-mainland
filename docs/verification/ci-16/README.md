# CI 1.6 evaluation

Three matched full runs per revision met both thresholds in the [frozen protocol](protocol.md). All three pairs finished sooner. Runner time decreased in two pairs. All three extra attempts with a browser timeout are included in [usage.csv](usage.csv) and [timeouts.json](timeouts.json).

| Metric in seconds | Control median | Candidate median | Change |
| --- | ---: | ---: | ---: |
| Workflow including queue | 1,364 | 1,206 | −11.58% |
| Sum of executed job durations | 15,676 | 14,586 | −6.95% |
| Campaign behavior steps | 5,077 | 4,197 | −17.33% |
| Resupply checkout step | 138 | 20 | −85.51% |
| Browser test steps | 6,788 | 7,053 | +3.90% |
| Campaign soak replay jobs | 1,388 | 1,468 | +5.76% |

The matched workflows used 47,005 runner-seconds on the control and 44,165 on the candidate, a 6.04% total reduction. Runner-seconds sum started-to-completed job intervals, including setup and teardown. GitHub rounds timestamps to seconds. This measure does not estimate billing. Component medians overlap and should not be added together.

| Pair and order | Control run | Candidate run | Elapsed A → B | Job total A → B |
| --- | --- | --- | ---: | ---: |
| 1 AB | [53124666159](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53124666159) | [53126829326](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53126829326) | 1,191 → 1,114 | 15,676 → 14,586 |
| 2 BA | [53133380164](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53133380164) | [53131176945](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53131176945) | 1,364 → 1,206 | 15,260 → 15,494 |
| 3 AB | [53135775026](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53135775026) | [53138745553](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53138745553) | 1,620 → 1,508 | 16,069 → 14,085 |

## Scope and reliability

- The [control](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/e85f0c48bfe41cba012987cf220665e9bd1dc4bf) is the main tree after PR #171. Its main push reused PR verification. Calibration used receipts from full PR checks 53086562228, 53097830108 and 53116146893. The [candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/0dddb47a59ce8532343bb32ba5b2ce74e6627c76) changes six CI and test files. The protocol commit was a5e550fec6e022d54c6315d874bdf3aca0053ccd.
- Refreshed durations feed the existing full browser and campaign schedulers. The touch shard with one worker now runs just the three isolated tests. Other workers take the six moved tests. Existing per-job limits, parallelism caps, timeout and diagnostics remain intact.
- Long-lived campaign workers and CI replay fragments use the existing game process collection thresholds. Automatic cyclic cleanup stays active and custom settings are respected. The local ABBA operations sample reduced CPU seconds from 34.836 to 32.158 with Python and 60.011 to 55.597 with Rust. Peak RSS in MB went from 406.19 to 408.16 and 438.04 to 454.44 respectively. These small samples do not establish a hosted replay speedup.
- Only the resupply checkout omits 4,008 unused zoom assets, 2,323,293,382 logical bytes on the frozen tree. Network traffic was not measured. Both local fixture variants, on both checkout layouts, exercised all six distinct desktop and touch scenarios across the two profiles. Four tests ran per profile. Two conditional skips per profile are covered in the other profile. Each layout requested the same 163 distinct asset paths. The normal export, full source and terrain tests retain the assets.
- Each successful benchmark run executed 38 jobs. Across all six we matched 172 browser identities and titles, shard worker counts, 274 campaign modules, all 3,262 existing unittest identities per backend, 12 identical Python skips also covered on Rust, and all six merged campaign replay digests from eight executions. The new worker initialization regression brings the candidate to 3,263 per backend. The local checksum warning in [local.txt](local.txt) comes from the intentional corrupted observation in test_remake_ci_gate.py.
- Unmatched attempts cost an additional 45,818 runner-seconds. Control [53119941055](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53119941055) timed out in desktop three visits. Control [53122222772](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53122222772) and candidate [53128773779](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53128773779) timed out in touch facilities. Each was replaced by a fresh full workflow. The 240-second timeout remains a reliability risk. No per-test retry was added.
- The hosted sample is small and subject to different machine speeds and competing work. In pair three the longest browser queue delays were 343 and 361 seconds. The final job before the gate on each successful candidate was a browser shard. See [diagnostics.json](diagnostics.json). These runs measure the combination of changes and cannot assign causality to one change.

## Integration check

PR #172 merged while the benchmark ran. Its [full check](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53137526802) tested the same tree as acd27f0cd24091e7b1e06c92305900ce8134afe5. The [integrated development commit](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/74271cca99ce0c94ce13e8e51998d2e6053e1a55) contains the identical six-file patch on this newer base. Its [full verification](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53141791616) is checked separately in [integration.json](integration.json). The integrated run passed all 38 active jobs in 19m 25s. Both backends retained all 3,270 tests from PR #172 and ran the additional regression. Browser identities, skip identities and replay digests matched. Neither run contributes to the matched timings. No performance estimate for the updated game is inferred from this integration check.

## Reproduction

From this archive directory use Python 3.11 or newer with assertions enabled.

```sh
shasum -a 256 -c --quiet SHA256SUMS
python3 -B compare.py | diff - results.json
python3 -B usage.py | diff - usage.csv
python3 -B diagnostics.py | diff - diagnostics.json
python3 -B summarize-gc.py
```

For source checks, run the commands below from the integrated source checkout with both parents available. Set E to the absolute path of this evidence directory. Use a Git version supporting sparse-checkout check-rules, optionally selected with GIT.

```sh
python3 -B "$E/integration.py" | diff - "$E/integration.json"
python3 -B "$E/calibrate.py"
python3 -B "$E/checkout.py" | diff - "$E/checkout.json"
```

For the original local probes, use the frozen candidate instead. Install the locked tools/browser-tests and tools/web-runtime dependencies and Chromium. Run local.sh with Bash, then probe.sh with Bash. The latter writes JSON lines to stderr. Run resupply.sh in a complete checkout and a separate checkout using the candidate resupply-ui sparse rules. Traces remain local. The collection scripts can refresh public workflow receipts while GitHub retains artifacts and logs. collect.py and case_ids.py take run IDs as arguments. timeouts.py reads unmatched.tsv. The archive stores timing receipts, case identities, replay hashes and a bounded failure summary. No raw browser profiles or game saves are included.
