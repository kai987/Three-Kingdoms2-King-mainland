# Coherent supply quotes in a complete spectator turn

**The clear-weather itinerary prototype failed the retention screen.** Its July turn 736 median was **1,608.95 ms**, 30.95 ms (1.96%) slower than the contemporaneous **1,578.00 ms** control. All four paired-session medians favored control. The prototype is available as a patch outside the game. The retained runtime needs another **178.00 ms** to reach 1,400 ms and **578.00 ms** to reach 1,000 ms.

## Complete-turn measurement

Each build had twelve restores of the same 227-02 seed 850501 save, in four pairs of fresh Chromium sessions on the same Apple M1 Pro. Instant observer mode timed the public command through simulation, validation, reply handling, complete view reconstruction and render. Restore, startup and hashing were outside the interval. The screen ran serially without profiling, campaigns or memory work. [Prospective protocol](benchmarks/observer-incremental-faction-planning/protocol.txt) · [Calculation and raw session medians](benchmarks/observer-coherent-supply-quotes/screen.json)

| July turn in ms | Minimum | Median | Mean | P95 | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Control | 1,443.50 | 1,578.00 | 1,594.61 | 1,801.10 | 1,801.10 |
| Prototype | 1,451.30 | 1,608.95 | 1,593.15 | 1,680.60 | 1,680.60 |

| Pair | First build | Control median | Prototype median | Milliseconds saved |
| --- | --- | ---: | ---: | ---: |
| 1 | Control | 1,562.70 | 1,616.70 | −54.00 |
| 2 | Prototype | 1,593.30 | 1,601.20 | −7.90 |
| 3 | Prototype | 1,536.90 | 1,572.70 | −35.80 |
| 4 | Control | 1,607.70 | 1,625.40 | −17.70 |

The screen required a 1.25% lower median, lower mean, three favorable paired medians and P95 within 5% of control. Only the mean and tail criteria passed. At this sample size P95 and maximum describe the same observation. The prototype missed the intermediate and primary targets by 208.95 ms and 608.95 ms respectively.

## What the prototype replaced

The initial instrumented control recorded about 127 ms in seasonal projection and physical input construction within live quotation pages. Those two costs suggested an opportunity to remove an entire traversal when expected and conservative weather are guaranteed to be identical over the journey. This led to a Python implementation at the fresh `Pass._city_routes(batch, plan, sources=...)` boundary. It consumes the current group before commitment and leaves cache hits on the existing path. [Initial attribution](benchmarks/observer-coherent-supply-quotes/profile-control.json) · [Prototype patch](benchmarks/observer-coherent-supply-quotes/clear-itinerary.patch.gz)

For each encountered direction the evaluator checks published snow and ice, the projected visible ice trajectory, each region/mode/reach's seasonal distribution and the arrival region's overnight rate. It determines the first day on which neutral rates can no longer be certified, with a conservative 90-day cap. One pass over eligible physical segments computes the published checkpoint meal, section-rounded seasonal duration, overnight food, and cargo exposure. The existing outward result still supplies the expected return departure. The conservative return uses its own departure and must independently fit the certified interval. Calls return their own writable forecast dictionary.

The proof removes repeated clipping, input construction and scalar expected/conservative projection on eligible cache misses. The generalized evaluator prices partial routes, mixed weather, ice and departures outside the certified interval. The horizon cap affects shortcut eligibility only. Whole-route published checkpoint pricing is covered by the focused route test. July did not exercise a natural published-checkpoint cache miss in the fresh group. Ordinary rolling cargo exposure, carried remainders, source/target room, escort strength, market prices, protected return stock, orders and command revalidation continue through existing code.

The implementation creates its context during live planning after the weather snapshot is known. Certificates belong to the existing dated weather snapshot and hold physical facts only. Source and destination resources remain live. The code introduces no foreign-runtime packet, buffer copy, resource ledger or startup precomputation. In particular, it does not precompute future commands.

## Online work and measurement boundary

The July command evaluated 70 candidate pages. Inside those pages the engine requested 83 fresh groups, representing 330 demand entries, 1,600 source entries and 4,621 source/demand combinations before eligibility. Median group size was two demands and two sources. Sixty-four groups returned zero fresh offers. The 440 fresh offers and 1,470 reused offers sum to all 1,910 logical offers.

The size probe observed 919 first physical-route lookups and 823 successful certificates. Across 1,404 seasonal lookups that reached the new boundary, 1,025 used the certified result, 206 exceeded its date limit and 173 used the general path for other eligibility failures. Preparing the keys, checking the interval, assembling results and keeping the original fallback path consumed a substantial part of the opportunity. In the final instrumented comparison, seasonal projection alone fell from 68.4 to 30.2 ms. Certification, leg pricing and whole-route assembly cost 45.2 ms together. These measurements isolate work inside a profiled build; the uninstrumented screen determined retention.

The table below partitions one detailed run per build by the innermost measured interval. Generator measurements stop at each yield. Inner WASM execution is subtracted from its enclosing route-search interval. Route preparation also includes Python policy graph traversal and bridge-side work. The category for quote construction includes uninstrumented operations inside ordinary, regional and granary builders. Instrumentation overhead and garbage collection affect the totals. [Partition and reconciliation](benchmarks/observer-coherent-supply-quotes/attribution.json) · [Control probe](benchmarks/observer-coherent-supply-quotes/final-attribution-control.json) · [Prototype probe](benchmarks/observer-coherent-supply-quotes/final-attribution-candidate.json)

| Exclusive milliseconds | Control | Prototype |
| --- | ---: | ---: |
| Source personnel and policy | 70.8 | 71.8 |
| Route preparation plus Python traversal | 39.5 | 39.7 |
| Legal route alternatives | 28.9 | 29.8 |
| Route shape lookup | 34.5 | 34.0 |
| Physical input construction | 70.0 | 24.2 |
| Seasonal projection | 68.4 | 30.2 |
| Seasonal lookup | 18.4 | 16.3 |
| Escorts and published provisions | 32.2 | 29.6 |
| Loading, delivery and cargo sizing | 89.2 | 82.0 |
| Quote construction and qualification | 118.0 | 111.3 |
| Paired trip and dated return | 25.2 | 24.0 |
| Fresh lane orchestration | 20.9 | 19.3 |
| Lane assembly, ranking and rejections | 102.9 | 96.1 |
| Existing WASM restore_route_legs | 6.2 | 6.3 |
| Existing WASM supply_forest | 3.8 | 4.1 |
| Clear interval certification | 0.0 | 5.3 |
| Clear leg pricing and lookup | 0.0 | 19.9 |
| Clear route assembly | 0.0 | 20.0 |
| **Subtotal inside pages** | 728.9 | 663.9 |
| Other worker and fetch work | 1140.2 | 1100.6 |
| Request outside fetch, including decode and hydration | 49.4 | 42.2 |
| Render | 38.7 | 35.6 |
| Other command work | 9.8 | 8.8 |
| **Complete instrumented command** | 1967.0 | 1851.1 |

The eight existing WASM supply-forest calls processed 50,048 request bytes and returned 142,040 bytes. One leg-restoration call processed 31,595 request bytes and returned 587,100 bytes. The prototype used the same calls and volumes. Published market provisions and seasonal forecasts remain separate. The raw evidence further splits expected/conservative projection and current/dated forecast preparation. Both diagnostic builds exclude time spent suspended at a generator yield. All 24 latency samples used production exports without those hooks.

## Correctness and memory

Two independent native sessions hashed the complete authoritative state before each fresh group. All 83 state hashes and ordered offer and failure receipts matched, as did all 70 full-page receipts including ranked alternatives. Within the candidate session a read-only shadow recomputed all 3,335 seasonal forecast calls in these groups at their actual departure times and compared every returned field in order. The fresh calls consumed no gameplay RNG. The July command's 107 chronological action/order entries, dispatch decisions, final RNG state and 59,116 cumulative draws, save checksum and complete reconstructed browser view checksum matched. [Control receipts](benchmarks/observer-coherent-supply-quotes/shadow-control.json.gz) · [Prototype receipts](benchmarks/observer-coherent-supply-quotes/shadow-candidate.json.gz) · [Hashes and observations](benchmarks/observer-coherent-supply-quotes/manifest.json)

July considered 90 fresh ordinary quotes and committed zero ordinary dispatches. A separate fixture priced and committed an ordinary Hepu–Yulin grain convoy independently with each evaluator. The offer, debited command book, cargo, escort, convoy record and post-dispatch save matched. The other focused test exercises both directions of an actual river route, expected/conservative dates on both sides of the certification limit, partial checkpoints, a caller changing its returned dictionary, and an ice change at the same tick. Both focused tests passed on Python and Rust. The existing weather and transport-coordination suites ran 54 tests per backend, including two backend-specific skips on Python. [Focused tests](benchmarks/observer-coherent-supply-quotes/itinerary_checks.py) · [Python results](benchmarks/observer-coherent-supply-quotes/focused-python.txt) · [Rust results](benchmarks/observer-coherent-supply-quotes/focused-rust.txt)

In the size run the largest window held 73 zone entries and 116 leg entries. The 823 result dictionaries occupied 213,980 shallow bytes in aggregate across their creation, and the 440 fresh Candidate objects and their attribute dictionaries occupied 66,904 shallow bytes. Neither figure measures retained process memory. The referenced route objects would occupy 3,377,634 bytes if serialized individually. The timed production path borrows those objects in Python. Only the separate size probe performs that serialization.

| One July size probe, before → after | Control | Prototype |
| --- | ---: | ---: |
| Main V8, MiB | 67.1 → 137.8 | 67.1 → 137.8 |
| Worker V8, MiB | 11.4 → 16.8 | 11.5 → 17.2 |
| Pyodide linear capacity, MiB | 195.1 → 195.1 | 195.1 → 195.1 |
| Aggregate browser RSS, MiB | 1,800.2 → 1,795.2 | 1,957.0 → 2,042.9 |

The size probes reported worker readiness at 2,591 and 2,551 ms. In the separate detailed timing runs GC overlapped 43.4 ms on control and 0.1 ms on the prototype. Neither measurement isolates the cost of an individual allocation or demonstrates a startup or long-run memory difference. [Control size probe](benchmarks/observer-coherent-supply-quotes/control-sizes.json) · [Prototype size probe](benchmarks/observer-coherent-supply-quotes/final-sizes.json)

The failed screen ended retention testing. The eight-pair confirmation, four five-turn windows and their 2,100-entry comparison, 720- and 180-turn campaigns, 27 reload checks, 100-turn memory soak, and candidate touch/restart and damaged-reply checks were not run. The short July differential and focused tests above are this prototype’s evidence. The retained build's Python and WASM payloads match control byte for byte. An earlier incremental-planning experiment remains archived separately.

## Reproduce the result

Use a disposable checkout of the technical commit listed below. Install the pinned Pyodide and Playwright dependencies, Chromium, and Rust 1.93.0 with its WASM target as in the project build. Set `JULY` to the full path of the verified turn-736 save. The file SHA-256 must be `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`. The published source save and Rust-based derivation instructions are in the [checkpoint reproduction notes](observer-incremental-faction-planning.md#reproduction).

```sh
set -eu
e=docs/benchmarks/observer-coherent-supply-quotes
npm ci --prefix tools/web-runtime --ignore-scripts
npm ci --prefix tools/browser-tests --ignore-scripts
(cd tools/browser-tests && npx playwright install chromium)
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust PYTHONPATH="$PWD/source"
python3 -B game/build_web.py --out build/coherent/control
python3 -B tools/campaign-checkpoints/verify-coherent-quotes.py "$JULY" >build/coherent/shadow-control.json
gzip -dc "$e/clear-itinerary.patch.gz" | git apply -
python3 -B game/build_web.py --out build/coherent/candidate
python3 -B tools/campaign-checkpoints/verify-coherent-quotes.py "$JULY" --shadow >build/coherent/shadow-candidate.json
PYTHONPATH=source:tests python3 -B "$e/itinerary_checks.py" -v
```

Serve `build/coherent` on loopback. Run the screen serially with no other benchmark active. Every script invocation starts a new Chromium process and each of its three measurements restores the input. The separate attribution commands run after timing.

```sh
set -eu
server=http://127.0.0.1:18665
i=0
for b in control candidate candidate control candidate control control candidate; do
  i=$((i+1))
  node tools/browser-tests/measure-saved-turn.mjs "$server/$b/" "$JULY" 3 >"build/coherent/screen-$i-$b.json"
done
for b in control candidate; do
  for mode in coherent-quotes coherent-quotes-size; do
    node tools/browser-tests/attribute-saved-turn.mjs "$server/$b/" "$JULY" "$mode"
  done
done
```

To recompute the screen, pool the twelve `samples[].ms` values per build. Use the ordinary median and arithmetic mean, and element twelve of the sorted sequence for nearest-rank P95. Pair the four per-session medians in chronological order. To reproduce the differential, compare the `checkpoint`, `batches`, `pages` and `receipts` fields of the two shadow JSONs. The separate `shadow` field records the number of reference recomputations. The initial probe used coarser labels. One later control diagnostic stopped during optional prototype-module discovery before advancing the turn; the corrected hook was applied to both detailed profiles. All eight screening sessions completed.

## Development branch delivery

| Artifact | Git commit |
| --- | --- |
| Accepted runtime source | [`826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/826005ac29bd8c4a15cfb49075fb1fda8cff6ad6) |
| Full CI technical commit | [`c9dbb96b96df2030271e297cfc795bf6dddbd4e2`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/c9dbb96b96df2030271e297cfc795bf6dddbd4e2) |
| Measured prototype and control evidence | [`8546158f63a573dac2bd33f8a2c13695687a49b1`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/8546158f63a573dac2bd33f8a2c13695687a49b1) |

The manually requested full CI workflow on the technical commit completed successfully. 34 jobs passed and 3 were skipped by workflow conditions. It checked the retained technical tree. The archived prototype's local verification is recorded above. This report and CI receipt are a documentation-only follow-up on `codex/observer-compute-kernels`. [Workflow run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48573558590) · [Job results](benchmarks/observer-coherent-supply-quotes/ci.json) · [Evidence file checksums](benchmarks/observer-coherent-supply-quotes/SHA256SUMS)
