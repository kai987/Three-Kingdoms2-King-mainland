# Stage 4.5 reproduction

## Recompute the result

Run from the evidence checkout with Python 3.11 or later and assertions enabled.

```sh
e=docs/benchmarks/observer-hotspots
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/namespace.py" | diff - "$e/namespace.json"
python3 -B "$e/verify.py" --profile | diff - "$e/profiles.json"
python3 -B "$e/verify.py" | diff - "$e/results.json"
```

The namespace check reads the two committed officers.py blobs identified in [builds.json](builds.json). It compares the entire generated ID range and exercises historical references, Unicode digits, noncanonical padding, oversized input and unhashable objects. The local regression tests also cover cache eviction, string subclasses and a change to experience. The new cases live in an existing registered module.

The verifier reads the Stage 4.5 raw files with the Stage 4.4 comparison functions. It also requires all four baseline inputs and command traces to match the retained Stage 4.4 build. No historical timings count as current samples. A comparison failure stops the script.

## Fresh run

Use a scratch evidence tree with an empty raw directory. Preserve the archived files. The original private input saves are external. Set BASE to the directory containing inputs/000.json, inputs/180.json, inputs/720.json and 735.json with the [registered hashes](../observer-negative-lane-optimization/identity.json). Use two clean checkouts for the builds in [builds.json](builds.json) and the toolchain from [Stage 4.4](../observer-allocations/REPRODUCE.md). OUT is an absolute scratch directory shared by both builds. In each checkout use ARM=A and NAME=control or ARM=B and NAME=candidate.

```sh
mkdir -p "$OUT"
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_web.py --out "$OUT/site-$ARM" > "$OUT/$NAME.json"
```

From the B checkout run the absolute path to local-tests.sh with Bash and PYTHON pointing to Python 3.14.2. This includes CI inventory checks for all six shards per backend and the separate Rust/WASM reference test. The browser diagnostics reuse the two pinned diagnostic modules built for Stage 4.4. Copy build/alloc-44/sites.so into OUT for the build identity check. Neither module is in the game builds.

```sh
e=docs/benchmarks/observer-hotspots
prev=docs/benchmarks/observer-allocations
mkdir -p "$e/raw"
python3 -B "$prev/builds.py" "$OUT" > "$e/builds.json"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18701 &
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18702 &
a=http://127.0.0.1:18701/
b=http://127.0.0.1:18702/
for arm in A B; do
    url=$a
    if [ "$arm" = B ]; then url=$b; fi
    sh "$e/profile.sh" "$arm" "$url" "$BASE/735.json"
    sh "$e/diagnostics.sh" "$BASE" "$arm" "$url"
done
sh "$e/offers.sh" "$a" "$b" "$BASE/735.json"
sh "$e/benchmark.sh" "$BASE" "$a" "$b" "$OUT/other.json"
```

The benchmark runs the frozen gate with the original uninstrumented Playwright runners. Run it serially with no overlapping tests, builds, campaign comparisons or profilers. Each window session advances five consecutive turns. Each July session restores the same save before each of three commands. The timing boundaries exclude startup, restoring and checksum comparison. All window saves and views must match. Each timed restored command must also yield the same save. A failed screen ends restored measurements without resampling. Recovery and memory tests use the same probes as Stage 4.4.

After the browser checks, run the following in each source checkout using the absolute path to the Stage 4.4 script. The working directory supplies the source, matching native library and catalogs. These native comparisons run outside the timing suite.

```sh
sh "$EVIDENCE/docs/benchmarks/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$OUT/years-$ARM"
```

Back in the evidence tree, compare the two separate streams. One compressed copy per identical pair is archived.

```sh
python3 -B docs/benchmarks/observer-allocations/check_campaigns.py "$OUT/years-A" "$OUT/years-B" | diff - "$e/campaigns.json"
```

## Reading the profile

- phases uses exclusive clocks on broad command boundaries. owners subdivides strategic activity. offers measures live candidate pages. functions wraps many more calls. Their scopes overlap and their instrumented clocks should be read separately. Some diagnostics ran concurrently with local checks. Only independent, uninstrumented commands determine speed.
- references captures predicate and sorting inputs, skipping the sort helper's nested classification. After the public turn, the worker checks and times the same two groups of inputs five times. This is a warm diagnostic, with the inputs already in memory. It omits call-site work, and grouping the inputs changes their temporal order. The raw identifiers are never exported.
- counts measures allocator traffic. Summing malloc, calloc and realloc gives request counts, including resizes. The byte count includes every requested size. sites attributes active bytecode locations and retains the 100 busiest per turn. Missing sites in that ranking may still allocate.
- The probe sessions check save and RNG receipts, with ordered decisions and reconstructed view checksums captured independently. The full-turn restoration gate and the consecutive-window test answer different questions. See [protocol.txt](protocol.txt).
