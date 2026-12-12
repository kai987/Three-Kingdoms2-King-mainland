# Stage 4.4 replay

## Verify the archive

From the evidence checkout, use Python 3.11 or newer with assertions enabled.

```sh
e=docs/benchmarks/observer-allocations
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/compare.py"
python3 -B "$e/analyze.py" | diff - "$e/results.json"
```

The [protocol](protocol.txt) fixes the decision rule. [Build identities](builds.json) cover the two loopback exports. The input saves are private. A fresh run needs the exact external files in BASE, with SHA-256 values from the [input registry](../observer-negative-lane-optimization/identity.json). Use the same Mac, Chromium 156.0.8078.4, Playwright installation under tools/browser-tests, pinned Rust 1.93.0, Python 3.14.2, Node 23.7.0 and Pyodide 314.0.7 for comparable timings. Allow full regression checks to finish before timing.

## Create scratch exports

Use separate clean checkouts for A and B from builds.json. In each run the following with ARM set to A or B and NAME set to control or candidate respectively. OUT is an absolute empty scratch path.

```sh
mkdir -p "$OUT"
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_web.py --out "$OUT/site-$ARM" > "$OUT/$NAME.json"
```

In a separate scratch copy of the evidence tree, use an empty raw directory at the same relative path. Preserve the original evidence. Run the local tests against B from its checkout, using the absolute path to local-tests.sh. Seventeen direct module-import checks also ran in fresh Python processes before timing. The standalone travel regression stays in the test suite of the candidate.

The initial candidate checkout predates its CI registration fix. Reproduce test discovery from the corrected technical commit in [ci.json](ci.json). The added registry entry is the only change between the two CI builds. These commands validate each shard and run the focused registry and lookup checks.

```sh
for backend in python rust; do
  for shard in 1 2 3 4 5 6; do
    MARCH_CORE_BACKEND=$backend python3 -B tools/ci/run_campaign_tests.py --list-only --shard "$shard" --shards 6
  done
done
PYTHONPATH=source:tests python3 -B -m unittest test_remake_ci_scoped_runner test_remake_hot_lookups
```

For count diagnostics prepare the pinned headers and compiler as in the [Stage 4.2 setup](../observer-pymalloc/REPRODUCE.md). Place a copy of [env.sh](../observer-pymalloc/env.sh) at build/pyodide-42/env if needed. The side modules are loaded only into local disposable diagnostic workers. They require the exact single-threaded CPython 3.14.2 ABI. Use the current project scripts to build the side modules and check their hashes against builds.json.

```sh
e=docs/benchmarks/observer-allocations
mkdir -p build/alloc-44 build/pyodide-42 "$e/raw"
bash docs/benchmarks/observer-pymalloc/count.sh
bash "$e/sites.sh"
python3 -B "$e/builds.py" "$OUT"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18691 &
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18692 &
a=http://127.0.0.1:18691/
b=http://127.0.0.1:18692/
for arm in A B; do
  url=$a
  if [ "$arm" = B ]; then url=$b; fi
  sh "$e/preflight.sh" "$BASE" "$arm" "$url"
  sh "$e/counts.sh" "$BASE" "$arm" "$url"
  for mode in sites callers; do
    node "$e/sites.mjs" "$url" "$BASE/735.json" "$mode" "$e/raw/$mode-736-$arm.json" build/alloc-44/sites.so
  done
done
python3 -B "$e/compare.py"
sh "$e/bench.sh" "$BASE" "$a" "$b"
sh "$e/after.sh" "$BASE" "$a" "$b" "$OUT/other.json"
```

## Interpretation

- The two count domains are CPython MEM and OBJ. Sum malloc, calloc and realloc calls. Requested bytes count each resize at its new size. These measures include transient buffers and allocator reuse. They cannot be interpreted as live objects, physical memory or milliseconds saved.
- The separate sites worker attributes requests to the active Python instruction and stores the top 100 locations per turn. Calls made within C routines can all be charged to a single Python line. Unattributed requests remain explicit. A separate callers worker uses Python wrappers to identify import sites and JSON character counts. All such workers perturb the workload. Only the simple count worker supplies the allocation totals. The first draft of the location probe aborted in a disposable worker. The corrected probe keeps the GIL for Python C API calls and reads pinned pointers as Python objects. No diagnostic clock enters a timing decision.
- The receipt worker runs five public commands per input, captures reconstructed browser-view, save and RNG receipts, and repeats the same save in a separate instrumented game session to compare ordered decisions and supply pages. The diagnostic probes also have to match turn, save and RNG.
- Two counterbalanced five-command blocks per checkpoint supply the window medians. The July screen and conditional confirmation use three restored commands per fresh session. The measured interval includes execution through rendering. Restore and checksum verification occur outside the clock. See [gate code](../observer-prepared-cargo-evaluation/recompute.py).
- Desktop and touch recovery use a fresh worker, compact save reload, and three injected view failures. Memory checks cover transferred buffers, reload, campaign switching and final checksum. Peak process RSS can count shared pages more than once. The inherited memory limits are 110% of control RSS and 120% of control WASM heap capacity on a 100-turn run. A 20-turn check is diagnostic only.
- For additional native parity run campaigns.sh from each revision with the opening input path and separate scratch output directories, then pass the two directories to check_campaigns.py. That check covers turn receipts and annual save round trips. Browser-view parity is established separately.
