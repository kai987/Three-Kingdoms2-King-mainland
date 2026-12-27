# CI 1.4 | Coverage passed, performance gate missed

**Status: development candidate only.** [Revision 9cf9ca29](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/9cf9ca29548139d4a7bb55f7ea3b8bbcb4674fd5) improved both measures in all three matched pairs against [main ce068a0f](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/ce068a0f79d800900a68f63affdd0d2e4fa94d4a). Both median improvements fell short of the predeclared 5% requirement. No approval for publication is implied.

[Protocol](protocol.md) · [Revision rationale](revision.md) · [Recomputed results](results.json) · [Job usage](usage.csv) · [Queue and worker diagnostics](diagnostics.json) · [Checksums](SHA256SUMS)

## Revised candidate

All measurements are full, non-publishing workflow dispatches with force_full on, spot_only off, and no verification reuse. The order was AB, BA, AB, with no overlapping study runs. A is the control. B is the development tree. Links lead to the original workflows.

| Pair | A elapsed | B elapsed | A runner seconds | B runner seconds |
|---|---:|---:|---:|---:|
| 1 | [19m36s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52143548920) | [18m43s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52146076593) | 14,383 | 14,179 |
| 2 | [19m23s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52150734803) | [17m56s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52148414448) | 15,731 | 14,186 |
| 3 | [19m52s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52153155635) | [19m23s](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52155593233) | 14,892 | 13,791 |
| **Median** | **19m36s** | **18m43s** | **14,892** | **14,179** |
| Sum | 3,531s | 3,362s | 45,006 | 42,156 |

Elapsed measures creation to completion, including queue time. Runner usage sums the full started-to-completed duration of each executed job including setup and teardown. Concurrent jobs each contribute their own duration. GitHub billing may differ.

| Measure | Control median | Candidate median | Change |
|---|---:|---:|---:|
| Elapsed | 1,176s | 1,123s | −4.51% |
| Total runner time | 14,892s | 14,179s | −4.79% |
| Browser jobs | 7,359s | 7,255s | −1.41% |
| Campaign jobs | 5,072s | 4,683s | −7.67% |
| Browser execution steps | 6,276s | 6,410s | +2.14% |
| Campaign execution steps | 4,470s | 4,107s | −8.12% |
| Checkout steps | 727s | 705s | −3.03% |
| Artifact download steps | 857s | 520s | −39.32% |

A 5% improvement required medians of at most 1,117 and 14,147 whole seconds respectively. The measured medians missed by 6 elapsed seconds and 32 runner seconds. The aggregate runner saving of 2,850 seconds (6.33%) does not meet the median criterion by itself. The absolute 17-minute and 220-runner-minute stretch goals were also missed. Step totals overlap job durations. Hosting and download performance varied. The three pairs do not support attributing every observed difference to a particular code change.

## Technical validation

- Each run passed all 38 active jobs on attempt one. The six conditional skips were identical. The source check compares workflow structure, limits, actual UI action sequences, test methods and timeouts to the control. No production game logic, assets, routing data or Pages workflow changed.
- Both arms ran 86 cases on desktop and 86 on touch exactly once, with no retries. The ordered case inventory within a shard may differ. Full discovery, aggregate coverage checks, real dialogs, tracing, screenshots and failure video remain enabled. Browser tests observe the current UI state and still assert readiness. Opening labels retain one match per expected faction and the full translated text comparison.
- Both backends retained 237 registered modules and all 2,748 original unittest identities. The candidate adds one worker accounting regression per backend, totaling 2,749 each. Five pre-existing native-only cases skip under Python. The Rust jobs ran every one of them. The raw per-job name inventories and skip identities are included alongside the timing receipts.
- The six campaign shards per backend still have two processes each and six jobs maximum concurrently across both backends. Each whole module runs in one process with its fixtures. A worker may take the next longest available module. Real process completion and exact module accounting are checked. The sum of absolute worker module-time differences across 12 jobs fell from a median 378.08s to 6.44s. This is a balance diagnostic, not a separate time saving.
- The browser matrix retains five full shards per device, four with two workers and one with a single worker. The scoped planner retains three per device. Replay concurrency, seeds, all parity checks and final release verification remain in place. Full browser jobs use a checked-hash bytecode directory created fresh within the job. There is no shared mutable campaign state or shared cache across runs.
- Resupply UI waits until WASM parity ends. The independently required resupply check is still selected if parity is skipped or fails. A failed required check blocks the gate. Median maximum browser queue time fell from 70s to 17s. The last test job was a browser job twice and a campaign job once. No changes were made to the immutable artifact or publication trust boundary.

## First iteration and accounting

The [initial implementation](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/46032da5409aa892493daf89c82c33b7f8fafeb7) was tested in [three separate pairs](first/usage.csv) using the [original protocol](first/protocol.md). Its [elapsed median rose 0.60% and runner median fell 4.23%](first/results.json). In the second candidate run a touch job waited 348s for a runner. The revised experiment changed scheduling and batched opening label checks. It uses a fresh matched series with no selection across revisions. All 12 hosted runs are accounted for. The first series used 86,144 job seconds and the second used 87,162, totaling 173,306. There were no unsuccessful or excluded hosted attempts in either series.

The separate local studies include the [original command-book profile](before.json), [observer pilot](ready.json), [browser readiness profile](raf.json), [opening profile](openprofile.json), [batched checks](batch.jsonl), [bytecode probe](cache.json) and [native sampling profile](epidemics.json). Their timings are illustrative. The local browser suite ran in stages, with [ten journeys](local-browser.txt), [a separate two-device layout check](local-layout.txt), and four revised opening journeys. The [local gate checks](local-revised.txt) include 113 tests on each backend. The queue fixture deliberately rejects import failure. Its initial local harness assumed 16 modules from 96 despite the weighted split. The corrected 80-module harness assigns 16 to shard one. The production partition was unchanged. Earlier CI 1.3 run directories outside the two series supply calibration only.

## Offline verification

Run from this archive checkout with Python 3.11 or newer and Node 24. The raw workflow evidence consists of public metadata, job and step durations, plans, bounded browser reports and per-backend timing and case inventories. No full logs, private saves, credentials or runtime artifacts are included.

```sh
set -eo pipefail
d=docs/verification/ci-14
(cd "$d" && shasum -a 256 -c SHA256SUMS)
for p in "$d" "$d/first"; do
  python3 -B "$p/compare.py" | diff -u "$p/results.json" -
  python3 -B "$p/usage.py" | diff -u "$p/usage.csv" -
  python3 -B "$p/verify_source.py" "$(cut -f2 "$p/series.tsv" | head -1)" "$(sed -n '2p' "$p/series.tsv" | cut -f2)"
done
python3 -B "$d/diagnostics.py" | diff -u "$d/diagnostics.json" -
python3 -B "$d/weights.py" | diff -u tools/browser-tests/full-case-durations.json -
python3 -B "$d/partition.py" | diff -u "$d/partition.txt" -
node "$d/placement.cjs" | diff -u "$d/placement.txt" -
```

The comparison scripts return a successful exit after reproducing a valid dataset. Inspect the boolean `passes` for the performance verdict. Both are false. [collect.py](collect.py) and [case_ids.py](case_ids.py) can refresh a disposable copy from GitHub while logs and artifacts remain available. The local scripts assume the pinned test toolchains are already installed. The browser scripts also require an existing verified build under build/web.
