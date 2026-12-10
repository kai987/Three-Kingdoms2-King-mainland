# Preparing cargo delivery inputs once per shipment search

**Decision. Keep the accepted runtime.** On July turn 736, the prepared evaluator removed 3,173 repeated route/snapshot lookups and returned the same net delivery on every price trial. The complete Chromium turn nevertheless took **1,616.30 ms at the median**, compared with **1,580.05 ms** for the contemporary control. The prototype was **36.25 ms slower (2.29%)**. Its code and focused tests are archived for reproduction.

## Complete public-command timing

The screen used the existing four-pair protocol, three identical restores per fresh browser session, all in instant spectator mode. It includes simulation, validation, worker response, complete view reconstruction and render. Browser startup, restore and independent hashing were outside the timer. No profiling, shadow replay, campaign or memory test ran concurrently with the screen. [Frozen protocol](benchmarks/observer-incremental-faction-planning/protocol.txt) · [All statistics](benchmarks/observer-prepared-cargo-evaluation/screen.json)

| July turn 736, milliseconds | Minimum | Median | Mean | P95 | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Control | 1,470.20 | 1,580.05 | 1,635.82 | 2,107.80 | 2,107.80 |
| Prototype | 1,454.70 | 1,616.30 | 1,654.39 | 2,027.40 | 2,027.40 |

| Pair | First build | Control median | Prototype median | Milliseconds saved |
| --- | --- | ---: | ---: | ---: |
| 1 | Control | 1,565.70 | 1,751.00 | −185.30 |
| 2 | Prototype | 1,590.40 | 1,607.90 | −17.50 |
| 3 | Prototype | 1,601.00 | 1,624.70 | −23.70 |
| 4 | Control | 1,569.70 | 1,547.10 | 22.60 |

The prospective criteria required at least a 1.25% median reduction, a lower mean, at least three favorable pairs, and P95 within 5% of control. Only the tail criterion passed. At twelve samples nearest-rank P95 and maximum are one observation. The fastest prototype turn was still above 1,400 ms. The retained runtime is **180.05 ms above the 1,400 ms milestone** and **580.05 ms above one second**.

| Restore position within a fresh session, median ms | Control | Prototype |
| --- | ---: | ---: |
| First (four samples each) | 1,764.80 | 1,788.30 |
| Second (four each) | 1,488.90 | 1,521.00 |
| Third (four each) | 1,580.05 | 1,616.30 |
| Second and third combined (eight each) | 1,532.55 | 1,549.55 |

The first observation tended to be slower in both builds. The repeat-only medians also favored control. These are descriptive breakdowns. All restores stayed in the gate.

## Where the rest of the turn went

An initial outer-stage control probe measured 554.2 ms for recovery transport outside its nested economic-plan timer, 199.8 ms for economic planning and 332.5 ms for the remaining strategic AI. A separate search probe found 528 synchronous searches and 3,701 tested gross amounts. That provided a concrete opportunity to remove repeated setup. View construction and encoding were substantial but their durations alone did not show that removing equipment descriptors would reduce command time. [Initial control probe](benchmarks/observer-prepared-cargo-evaluation/control-cargo-turn.json)

One additional broad probe per build timed the existing candidate-page boundary separately. Each elapsed interval belongs to the innermost active measured stage. In the control fetch, **1,150.1 ms lay outside candidate pages**. Major owners were other strategic AI (355.6 ms), economic planning (209.3 ms), view construction (124.2 ms), arrivals (121.5 ms) and validation (103.2 ms). This accounts for the earlier roughly 1.14-second residual without treating it as network traffic. The measurements below describe these specific instrumented commands. [Control stages](benchmarks/observer-prepared-cargo-evaluation/broad-control.json) · [Prototype stages](benchmarks/observer-prepared-cargo-evaluation/broad-candidate.json)

| Exclusive milliseconds | Control | Prototype |
| --- | ---: | ---: |
| Transaction snapshot | 25.0 | 25.3 |
| Economic planning | 209.3 | 198.8 |
| Transport outside candidate pages | 58.1 | 53.7 |
| Candidate page evaluation | 534.5 | 496.2 |
| Settlement and calendar | 49.1 | 46.8 |
| Remaining strategic AI | 355.6 | 335.1 |
| Arrivals | 121.5 | 114.8 |
| Required validation | 103.2 | 96.0 |
| View construction | 124.2 | 107.3 |
| Other command and simulation | 32.5 | 29.3 |
| Compact view packing | 3.5 | 3.5 |
| Response encoding | 54.4 | 51.6 |
| Worker dispatch | 5.5 | 5.1 |
| Worker boundary and fetch remainder | 8.2 | 5.6 |
| Main-thread response decoding | 30.5 | 16.6 |
| Main-thread hydration | 28.4 | 21.6 |
| Other request handling | 0.1 | 0.0 |
| Render including map | 37.5 | 35.7 |
| Other public command | 8.8 | 8.3 |
| **Complete instrumented turn** | 1789.9 | 1651.3 |

The boundary remainder includes Python-to-JS conversion, message transfer, worker scheduling and timer overhead. Conversion took 0.9 ms on control and 0.7 ms on the prototype, within that remainder. Both responses were 5,323,138 bytes. GC overlapped 52.4 and 37.9 ms respectively during the broad worker probes; this time is already represented in elapsed time. It cannot be attributed to a particular kind of object from these observations.

## What the experiment changed

The existing minimum-load search tests the hold capacity, a proportional guess, neighboring values and, when necessary, a binary search. The existing implementation already memoizes the daily weights and many cargo-loss results. Regional procurement normally supplies its route parts and list of hazards before the search. Those computations cannot be counted as savings for every load.

Within the existing synchronous supply quote scope, the prototype resolves the current cargo mode, position, weights and existing loss function one time. Ordinary and granary quotes use the physical delivery directly. For regional and military relief, each unapplied hazard is resolved to its numerator and denominator in the original order. Every trial performs integer loss from the same initial remainder, followed by each hazard's individual floor. A blocked route continues to deliver zero. Zero need or zero room returns before accessing route or hazard data. One-off/public forecasts and shipment searches outside the scheduler's price scope use the existing scalar behavior.

There is one closure per prepared physical projection and an additional callback only for applicable relief hazards. The captured weights reuse their existing representation. The prototype creates no new cross-search cache or transfer buffer. The callback's references expire with the synchronous search; the next search reads its inputs after preceding orders. Initialization, closure lifetime and cleanup all fall inside the timed turn. Resource eligibility, personnel selection and final command revalidation remain at their existing entry points. [Archived source patch](benchmarks/observer-prepared-cargo-evaluation/prototype.patch.gz)

| Actual July search work | Control | Prototype |
| --- | ---: | ---: |
| Ordinary/granary gross-load searches | 413 | 413 |
| Regional/relief searches | 115 | 115 |
| Tested loads / loss-function calls including result-cache hits | 3,701 | 3,701 |
| Route/snapshot lookups during the searches | 3,701 | 528 |

The targeted worker probe measured **82.4 ms** across the instrumented search path on control and **50.1 ms** on the prototype. Control spent 17.4 ms in physical dispatch, 24.2 ms in published-weight selection and 3.1 ms in snapshot lookup. Prototype preparation and snapshot lookup took 7.6 and 0.7 ms respectively. The loss function and its existing result cache used 15.7 versus 16.6 ms. The trial callback (including any hazards) used 10.4 versus 10.1 ms. Minimum search overhead was 8.7 versus 9.6 ms. The outer ordinary and relief setup intervals captured the remainder. There were 138 one-trial searches where the preparation could not amortize across several amounts. The number of nested timing calls also fell, so the 32.3 ms diagnostic difference cannot be interpreted as complete-turn savings. The uninstrumented result did not establish a net benefit. [Control cargo costs](benchmarks/observer-prepared-cargo-evaluation/control-cargo-search.json) · [Prototype cargo costs](benchmarks/observer-prepared-cargo-evaluation/candidate-cargo-search.json)

## Correctness and memory scope

Separate native sessions from the identical save matched at all 83 fresh-group input state hashes and all 70 candidate pages. They produced the same 1,910 logical offers (440 fresh and 1,470 reused), ordered failures, ranked alternatives, selected outcomes and **107 chronological AI actions/orders**. Every one of the 528 searches also matched on the full ordered sequence of **3,701 (gross, delivered) pairs** and the final result. The recorder invokes the real delivery callback once per actual probe. It never issues another command. RNG ended at state 344408182 with 59,116 draws. Save and complete browser-view checksums matched in the outer and cargo diagnostics. All 24 uninstrumented samples had that same final save. The outer-stage and search probes also returned the same complete view; differences in diagnostic wall time are excluded from the gate. [Control trace](benchmarks/observer-prepared-cargo-evaluation/trials-control.json.gz) · [Prototype trace](benchmarks/observer-prepared-cargo-evaluation/trials-candidate.json.gz) · [Identities and hashes](benchmarks/observer-prepared-cargo-evaluation/manifest.json)

The four focused tests covered the first gross load meeting demand and its predecessor, insufficient room, zero need and capacity, ordered hazards with intermediate rounding, repeated trial amounts with a nonzero initial remainder, partial progress, mixed river-route segments, and a freeze and thaw at the same game tick. A separate real Hepu–Yulin ordinary convoy used the quoted cargo, escort and command book and produced the same post-dispatch save. July itself selected no ordinary dispatch. Both Python and Rust backends passed these four checks and the 31 tests in the existing logistics V2.1 and winter forecast modules. [Focused cases](benchmarks/observer-prepared-cargo-evaluation/prepared_cargo_checks.py) · [Python](benchmarks/observer-prepared-cargo-evaluation/focused-python.txt) · [Rust](benchmarks/observer-prepared-cargo-evaluation/focused-rust.txt)

In the single broad July probes, Pyodide linear capacity stayed at 195.1 MiB for both builds. Browser RSS went from 1,805.0 to 1,821.5 MiB on control and from 1,960.9 to 2,048.7 MiB on the prototype. These are point samples with different starting footprints. Python tracked-object counts and per-realm V8 heaps were not collected. The failed screen stopped the independent 24-restores-per-build confirmation, four five-turn windows, 720- and 180-turn campaigns with 27 reloads, 100-turn memory sequence, and candidate restart/touch checks. There is no new long-run parity or memory conclusion.

## Reproduction

Use a disposable checkout of the technical commit listed below. Its game and simulation source trees match the reviewed control. Install the pinned Pyodide and Playwright dependencies and Chromium; use Rust 1.93.0 with the repository's WASM target. Set `JULY` to the verified 227-02 seed 850501 input. [Checkpoint acquisition and exact byte reproduction](observer-incremental-faction-planning.md#reproduction)

```sh
set -eu
e=docs/benchmarks/observer-prepared-cargo-evaluation
npm ci --prefix tools/web-runtime --ignore-scripts
npm ci --prefix tools/browser-tests --ignore-scripts
(cd tools/browser-tests && npx playwright install chromium)
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust PYTHONPATH="$PWD/source"
python3 -B game/build_web.py --out build/cargo-eval/control
python3 -B tools/campaign-checkpoints/verify-coherent-quotes.py "$JULY" --cargo-trials > build/cargo-eval/trials-control.json
gzip -dc "$e/prototype.patch.gz" | git apply -
python3 -B game/build_web.py --out build/cargo-eval/candidate
python3 -B tools/campaign-checkpoints/verify-coherent-quotes.py "$JULY" --cargo-trials > build/cargo-eval/trials-candidate.json
cmp build/cargo-eval/trials-{control,candidate}.json
for backend in python rust; do
  MARCH_CORE_BACKEND="$backend" PYTHONPATH=source:tests python3 -B -m unittest discover -s "$e" -p prepared_cargo_checks.py -v
done
```

Serve `build/cargo-eval` on loopback. The two Python archives from the measured exports have different SHA-256 values and share identical WASM bytes. Source fixtures, game data and build dependencies are shared. The [manifest](benchmarks/observer-prepared-cargo-evaluation/manifest.json) records the actual build identifiers, payload hashes, machine, browser and save.

```sh
set -eu
base=http://127.0.0.1:18665
i=0
for b in control candidate candidate control candidate control control candidate; do
  i=$((i+1))
  node tools/browser-tests/measure-saved-turn.mjs "$base/$b/" "$JULY" 3 >"build/cargo-eval/screen-$i-$b.json"
done
python3 "$e/recompute.py" build/cargo-eval
for b in control candidate; do
  for detail in cargo-turn cargo-search; do
    node tools/browser-tests/attribute-saved-turn.mjs "$base/$b/" "$JULY" "$detail"
  done
done
```

The saved JSON samples include the restore position in array order. Running [recompute.py](benchmarks/observer-prepared-cargo-evaluation/recompute.py) without arguments reproduces the published gate, including paired-session medians and first/repeated-restore statistics.

## Development branch delivery

| Artifact | Git commit |
| --- | --- |
| Accepted runtime source | [`826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/826005ac29bd8c4a15cfb49075fb1fda8cff6ad6) |
| Full CI technical commit | [`8616fc66be5b46aaae257ee56a0a45665d50f727`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/8616fc66be5b46aaae257ee56a0a45665d50f727) |
| Measured prototype and control evidence | [`e8ddc76b85ce2f4ae92471d646898047ea959967`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/e8ddc76b85ce2f4ae92471d646898047ea959967) |

The manually requested full CI workflow on the technical commit completed successfully. 34 jobs passed and 3 were skipped by workflow conditions. It checked the retained technical tree. The archived prototype's local verification is recorded above. This report and CI receipt are a documentation-only follow-up on `codex/observer-compute-kernels`. [Workflow run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48581495315) · [Job results](benchmarks/observer-prepared-cargo-evaluation/ci.json) · [Evidence file checksums](benchmarks/observer-prepared-cargo-evaluation/SHA256SUMS)
