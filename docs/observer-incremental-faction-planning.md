# Incremental faction planning in spectator turns

**Decision. Keep the existing scheduler.** In July turn 736, carrying clean city records across sequential orders saved **11.95 ms (0.73%)** at the complete browser-turn median. The minimum useful improvement set before timing was 1.25% (20.50 ms at the measured control). The prototype removed substantial work inside recovery planning, but the screen was inconclusive for a useful end-to-end improvement. Its source is archived as an optional patch.

## Complete browser time

Fresh Chromium 156.0.8078.4, Apple M1 Pro, Pyodide 314.0.7, WASM, instant observer mode. Both exports used identical inputs. Each sample restored the same July save before timing the public command through simulation, validation, worker reply, view reconstruction and render. Startup, restoration and independent hashing were outside the timer. The four pairs ran serially without concurrent profiling or campaign work. All 24 samples are included.

| July turn 736, milliseconds | Min | Median | Mean | P95 | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current runtime | 1,465.50 | 1,640.15 | 1,627.11 | 1,775.40 | 1,775.40 |
| Incremental prototype | 1,431.90 | 1,628.20 | 1,610.11 | 1,839.80 | 1,839.80 |

| Session pair | Execution order | Control median | Prototype median | Milliseconds saved |
| --- | --- | ---: | ---: | ---: |
| 1 | Control first | 1,646.40 | 1,628.00 | 18.40 |
| 2 | Prototype first | 1,550.00 | 1,531.00 | 19.00 |
| 3 | Prototype first | 1,639.20 | 1,671.60 | −32.40 |
| 4 | Control first | 1,641.10 | 1,635.50 | 5.60 |

The mean improved 17.00 ms and three pairs favored the prototype. Nearest-rank P95 increased 3.63%, inside the 5% tolerance. With twelve samples P95 and maximum are the same observation. The median missed the screen threshold, so the independent 24-restores-per-build confirmation was not run. The later correctness windows are excluded from this latency decision. The historical 1,579.70 ms screening median was not used as the control. [Prospective protocol](benchmarks/observer-incremental-faction-planning/protocol.txt) · [Recomputed statistics](benchmarks/observer-incremental-faction-planning/july-screen.json)

The retained runtime is **240.15 ms above 1,400**, **640.15 ms above 1,000**, and **690.15 ms above 950**. The prototype gaps are 228.20, 628.20 and 678.20 ms respectively.

## Work removed and work remaining

The diagnostic worker instruments the budget and economic loops, source preparation, candidate evaluation and lane invalidation. Elapsed time is attributed to the innermost active measured interval. Untagged interpreter, worker, native and rendering work remains in the full-turn measurement. The diagnostics and latency screen are separate runs.

| Recovery-phase work, July | Control | Prototype |
| --- | ---: | ---: |
| Synchronous phases / plans / lane refreshes | 12 / 34 / 27 | 12 / 34 / 27 |
| City rows visited by each of the base and enriched builders | 1,780 | 476 |
| Budget and forecast pairs carried forward without materialization | 0 | 1,304 |
| Convoy visits in base and enriched loops, respectively | 1,216 / 1,216 | 134 / 134 |
| Additional convoy / march visits to build the phase index | 0 / 0 | 406 / 24 |
| March visits in base and enriched loops, respectively | 68 / 68 | 6 / 0 |
| Logical offers considered / reused city offers | 1,910 / 1,470 | 1,910 / 1,470 |

The 48 planning calls outside recovery continued through the existing path. Fresh versus reused candidate counts were unchanged in the final implementation. At their maxima, individual contexts held 84 city records and 44 endpoint references to convoys. Opening a phase index and reading live obligations added measured work. The subset builder continued to use the same economic and military calculations for affected cities. It also reused source personnel information after verifying actual committed orders. [Mutation and ownership contract](benchmarks/observer-incremental-faction-planning/mutation-contract.md)

In the diagnostic replay the tagged recovery spans outside candidate evaluation totaled 111.4 ms on control and 61.3 ms on the prototype. Copying base and enriched rows accounted for 9.5 ms on control. Forecast evaluation still took 14.1 ms on the prototype (14.5 ms on control). Candidate evaluation used 488.2 ms on the prototype and 499.8 ms on control. This much larger cost remained even when the row visits fell by 73.3%. The 50.1 ms difference in tagged planning time is a single instrumented observation, not a measured 50.1 ms reduction in turn latency. [Control attribution](benchmarks/observer-incremental-faction-planning/attribution-control.json) · [Prototype attribution](benchmarks/observer-incremental-faction-planning/attribution-candidate.json)

## Correctness and scope

The initial local-purchase and ordinary-dispatch slice rebuilt on other channels. Its July replay preserved all 1,910 offers, the selected decisions, action sequence, RNG, view and save. It reused 938 offers. July committed local purchases and granary/regional orders, with **zero ordinary dispatches**. A separate fixture exercised an actual ordinary dispatch, checking both endpoints, departure of the escort and the independent writable public plan. Adding verified handling for granary and regional dispatches restored reuse to 1,470. [Slice](benchmarks/observer-incremental-faction-planning/slice.jsonl) · [Expanded replay](benchmarks/observer-incremental-faction-planning/expanded.jsonl)

Four five-turn windows began at turns 1, 181, 721 and 736. Separate native sessions replayed the same commands. Their ordered full quote streams before truncation, returned alternatives and per-demand reason maps matched on **669 pages**, including all 70 July pages. The native save, view, RNG state and draw count, scheduler decisions, and **2,100 chronological order/action entries** matched. A separate browser replay compared the complete canonical view and save twice for each of the 20 turns. Absolute browser and native view hashes describe different representations. [Parity totals](benchmarks/observer-incremental-faction-planning/parity-summary.json) · [Browser receipts](benchmarks/observer-incremental-faction-planning/view-parity.jsonl)

After actual commands the shadow verifier reconstructed 450 plans from live authoritative state, including ordered budgets, forecast receipts, commitments, active personnel and source eligibility. It did not issue a second order. All 22 observed July recovery orders took a recognized update (11 granary, 9 local, 2 regional); there were zero July fallbacks. Three actual army-relief orders in the opening window used the conservative fallback. [Control decision receipts](benchmarks/observer-incremental-faction-planning/pages-control.jsonl.gz) · [Prototype receipts and shadow checks](benchmarks/observer-incremental-faction-planning/pages-candidate.jsonl.gz)

The three focused tests cover a paid dispatch with shared personnel, changed arrival date, failed compound action, removed convoy and changed ownership, unrelated reverse-history eviction, retiming and removal of another city's pre-meal wharf receipt, an active transshipment feeder across save/load, and independent public plan records. Failure and retiming use controlled state transitions; their assertions compare the next plan against an unrestricted rebuild. Both backends passed the three tests. The existing two test modules ran 54 tests per backend, with two backend-specific skips on Python. [Python results](benchmarks/observer-incremental-faction-planning/focused-python.txt) · [Rust results](benchmarks/observer-incremental-faction-planning/focused-rust.txt)

## Memory, recovery and verification limits

An independent three-turn desktop diagnostic restored the July save, advanced three times, reloaded three times, switched scenario and restored the original. Both builds preserved the continued save checksum. Pyodide linear capacity stayed at 195.1 MiB in both. The instrumented July worker found zero prototype contexts in its tracked objects after the completed turn. The short diagnostic does not establish a long-run memory or startup improvement.

| Point | Control / prototype tracked Python objects | Control / prototype worker V8, MiB | Control / prototype main V8, MiB | Control / prototype browser RSS, MiB |
| --- | ---: | ---: | ---: | ---: |
| Post-load | 378,354 / 378,356 | 20.4 / 20.4 | 71.5 / 66.9 | 1,965 / 1,986 |
| After three turns | 581,806 / 586,393 | 20.9 / 20.9 | 73.2 / 51.5 | 1,958 / 1,953 |
| After third reload | 541,060 / 542,417 | 9.9 / 9.9 | 128.9 / 87.8 | 2,103 / 2,032 |

One untimed startup per build measured 3,535 ms and 3,496 ms respectively. Startup and RSS are descriptive only. The failed median screen ended the retention process before the 100-turn memory soak or the 720-/180-turn campaign comparisons and their 27 reload checks. No complementary runtime experiment was started. [Control memory series](benchmarks/observer-incremental-faction-planning/memory-control.json) · [Prototype memory series](benchmarks/observer-incremental-faction-planning/memory-candidate.json)

The retained technical build recovered from each of three malformed or stale committed replies with one command and one full-state read, then reproduced continuation after worker restart. Both desktop and touch-emulated Chromium were exercised. Its Python runtime archive and WASM module match the control byte for byte. [Desktop recovery](benchmarks/observer-incremental-faction-planning/recovery-desktop.json) · [Touch-emulated recovery](benchmarks/observer-incremental-faction-planning/recovery-touch.json) · [Build and checkpoint hashes](benchmarks/observer-incremental-faction-planning/inputs-and-builds.json)

## Reproduction

Use a disposable checkout of technical commit `2a427eaeb220e7beadecfab566cd7153f1008f69`. Its `source/` tree is identical to the reviewed branch at `f40816d95816a8bb4feb4cc34bc5cb52f73fbedf` and the accepted runtime at `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`. The optional patch, instrumentation and dependency tests are outside runtime exports. The records from the control and prototype exports report the reviewed Git base; their distinct Python archive hashes identify the exact payloads.

Use the archived 227-02 seed 850501 inputs at offsets 000, 180 and 720. To reconstruct the July input, use the archived `summer.py` with the 720 save at its original base `710c7f0a86bf6b287c3b843ac0fc782e0b297b0c`. The three decompressed files matched the timing inputs byte for byte. Running that generator with the base revision’s Rust backend reproduced the exact July SHA. Its Python backend produced the same logical save and embedded checksum but a different JSON key order. Use the Rust-generated bytes for this benchmark and check each file SHA before measuring. The separate scenario switch used the 184-02 observer opening, seed 850502. [Source checkpoints](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/de4a8a9242291d878a3074c415ec4a98c6388220/validation/v3085/raw/long/227-02-850501) · [Archived July save generator](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/d0eba5ae49dac1fddb237f65f8247b0e250ed41f/summer.py)

From the technical checkout, build both versions with the same pinned native/WASM and Pyodide dependencies. The browser harness uses the repository's Playwright installation and Chromium channel. Set `SAVES` to the directory with the four decompressed JSON inputs. The duplicate replay below executes an independent session per build.

```sh
set -eu
e=docs/benchmarks/observer-incremental-faction-planning
npm ci --prefix tools/web-runtime --ignore-scripts
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
npm ci --prefix tools/browser-tests --ignore-scripts
(cd tools/browser-tests && npx playwright install chromium)
export MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 PYTHONPATH="$PWD/source"
python3 -B game/build_web.py --out build/paired/control
python3 -B tools/campaign-checkpoints/verify-recovery-planning.py \
  "$SAVES/735.json" "$SAVES/720.json" "$SAVES/180.json" "$SAVES/000.json" \
  --turns 5 >build/paired/pages-control.jsonl
gzip -dc "$e/prototype.patch.gz" | git apply -
python3 -B game/build_web.py --out build/paired/candidate
PYTHONPATH=source:tests python3 -B "$e/recovery_planning_checks.py" -v
python3 -B tools/campaign-checkpoints/verify-recovery-planning.py \
  "$SAVES/735.json" "$SAVES/720.json" "$SAVES/180.json" "$SAVES/000.json" \
  --turns 5 --shadow >build/paired/pages-candidate.jsonl
```

Serve `build/paired` on loopback, e.g. `python3 -m http.server 18665 --bind 127.0.0.1 --directory build/paired`. Run the serial timing loop in another shell after the exports are ready. Each invocation launches a fresh browser. Leave profiling, memory probes and other campaigns idle during this loop.

```sh
set -eu
server=http://127.0.0.1:18665
i=0
for b in control candidate candidate control candidate control control candidate; do
  i=$((i+1))
  node tools/browser-tests/measure-saved-turn.mjs "$server/$b/" "$SAVES/735.json" 3 \
    >"build/paired/screen-$i-$b.json"
done
for b in control candidate; do
  node tools/browser-tests/attribute-saved-turn.mjs "$server/$b/" "$SAVES/735.json" faction-planning
  node tools/browser-tests/measure-supply-memory.mjs "$server/$b/" "$SAVES/735.json" "$SWITCH_SAVE" desktop 3
done
node tools/browser-tests/compare-supply-windows.mjs "$server/control/" "$server/candidate/" \
  "$SAVES/735.json" "$SAVES/720.json" "$SAVES/180.json" "$SAVES/000.json"
```

Use the pooled median of each build's twelve `samples[].ms` values and the median of each group of three for the paired-session comparison. To reproduce the parity count, compare each decompressed control JSONL object with the corresponding candidate object's `receipts`, then sum `order_entries` across their twenty turn rows. Failure maps are hashed as ordered key/value lists. Army/convoy planner callbacks are represented by type, alongside their actual quotes and budgets. Browser `ms` values from the correctness windows were retained for transparency and excluded from the latency screen.

## Technical verification and delivery

| Artifact | Commit |
| --- | --- |
| Retained runtime source | [`826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/826005ac29bd8c4a15cfb49075fb1fda8cff6ad6) |
| Full CI technical build | [`2a427eaeb220e7beadecfab566cd7153f1008f69`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/2a427eaeb220e7beadecfab566cd7153f1008f69) |
| Screen, parity and memory evidence | [`263e9f4c62e61eca4e612e34f4690446143753b0`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/263e9f4c62e61eca4e612e34f4690446143753b0) |

The full workflow on the technical commit concluded **success**. 34 jobs succeeded and 3 were skipped by workflow conditions. The measured prototype was tested locally and archived outside the runtime. This report and the CI receipt are a documentation-only follow-up on the development branch. [Exact GitHub Actions run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48564523222) · [Per-job results](benchmarks/observer-incremental-faction-planning/ci.json) · [File checksums](benchmarks/observer-incremental-faction-planning/SHA256SUMS)
