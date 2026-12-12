# Stage 4.2 reproduction

## Recompute the submitted evidence

Run from the repository root using Python 3.11 or later. All raw files, including the two independent timing stages when reached, are covered by the recursive manifest.

```sh
e=docs/benchmarks/observer-pymalloc
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/verify.py"
python3 -B "$e/analyze.py" | diff - "$e/results.json"
```

## Build the three exports

Start from a disposable checkout at `d15e56eef0c43c8be90a5e08856a0f24d8786a65` and copy this evidence directory into it with an **empty** raw subdirectory. Assumptions are macOS arm64, APFS clone support, BSD sed, Python 3.14.2, Emscripten 5.0.3, Rust 1.93.0 with wasm32-unknown-unknown, Node and the locked npm dependencies in tools/web-runtime and tools/browser-tests. BASE points to the directory containing the original external checkpoints inputs/000.json, inputs/180.json, inputs/720.json and 735.json. Their SHA-256 digests are pinned in [the input registry](../observer-negative-lane-optimization/identity.json). No save is published.

```sh
set -eu
e=docs/benchmarks/observer-pymalloc
d=build/pyodide-42
mkdir -p build/cython-pilot
uv venv --python 3.14.2 build/cython-pilot/venv
git clone https://github.com/emscripten-core/emsdk.git build/cython-pilot/emsdk
git -C build/cython-pilot/emsdk checkout f580e3025763bdeb407f70e933bf17c51bdc9c1f
build/cython-pilot/emsdk/emsdk install 5.0.3
build/cython-pilot/emsdk/emsdk activate 5.0.3
bash "$e/build.sh" > "$d-build.log" 2>&1
```

The scripts use the same tool paths as the original run. They expect fresh build directories. The script retrieves the official Python tarball, the Pyodide release source and its matching static libraries. It checks the three input hashes before extraction. Compilation uses the pinned Pyodide patches, Setup.local, compiler options, sysroot, and a fixed SOURCE_DATE_EPOCH for both builds. B and C each compile CPython from source and link the release's static third-party libraries and Pyodide bridge with a freshly compiled main object. B uses --without-pymalloc, C uses --with-pymalloc. The stock Pyodide standard library remains in use. C updates only the two allocator metadata entries in the relocatable sysconfig module. The measured application uses the same game files, Python bundle, AI WASM, browser worker and front end in every arm.

The official static exporter creates A and checks its normal pins. B and C are separate benchmark copies with matching regenerated content manifests. This procedure never changes the production install, pinning, source tree or CI build inputs. Confirm that B matches the official pyconfig.h and that C differs by exactly WITH_PYMALLOC. Compare archive membership, individual changed objects, asset digests and the Node import smoke logs to [builds.json](builds.json). A's package was built upstream at a different timestamp. Compare the local rebuilds to each other for isolation.

## Fresh Chromium replays

From the evidence checkout, start one loopback server per export in separate terminals. The fourth URL serves the historical Stage 4.1 mimalloc build from `359093fc05d754b04d2690a4bb95d05a176d4fbb` for the separate allocation and phase diagnostics only. Recreate that static export with the normal pinned build_web.py if needed.

```sh
node "$e/serve.cjs" "$d/site-A" 18691
node "$e/serve.cjs" "$d/site-B" 18692
node "$e/serve.cjs" "$d/site-C" 18693
node "$e/serve.cjs" build/pyodide-41/candidate 18694
```

Keep the foreground measurement host free of competing workloads. In the original run some untimed preflight sessions overlapped compilation. Preflight clocks and allocation diagnostics do not enter the timing gates. The instrumented profiles and uninstrumented acceptance sessions run serially.

```sh
sh "$e/preflight.sh" "$BASE" A http://127.0.0.1:18691/
sh "$e/preflight.sh" "$BASE" B http://127.0.0.1:18692/
sh "$e/preflight.sh" "$BASE" C http://127.0.0.1:18693/
python3 -B "$e/verify.py"
node "$e/profile.mjs" http://127.0.0.1:18691/ "$BASE/inputs/720.json" counts "$e/raw/counts-A.json" "$d/count.so"
node "$e/profile.mjs" http://127.0.0.1:18694/ "$BASE/inputs/720.json" counts "$e/raw/counts-M.json" "$d/count.so"
sh "$e/gate.sh" "$BASE" "$d/count.so"
sh "$e/after.sh" "$BASE" "$d/other.json"
python3 -B "$e/analyze.py"
```

The existing Stage 4.1 receipt driver verifies the live allocator name via CPython, then runs five public turns and an independent instrumented five-turn replay in each actual worker. The chronological order digest includes AI strategy state. The alternative, offer and failure digests preserve insertion order. Save export and canonical view hashing occur outside the timed command. July sessions restore the same input before each of three commands. Windows instead advance five turns from a single restore.

## Diagnostics

The C side module is loaded only in the isolated count workers. It wraps the actual configured CPython MEM and OBJ domains, delegates to the installed allocator, and restores it at the end of each command. Arrays contain malloc, calloc, realloc, non-null free and requested bytes in that order. These measure API calls, including interpreter work and a small amount of probe setup/return overhead. Requested bytes include reallocations and do not measure live memory or Python object lifetimes.

The phase sessions use separate workers with the archived nested phase profiler, GC callbacks and before/after heap capacity. Collection time overlaps phase totals. The timing gate and memory runs contain no allocator wrapper. Memory snapshots use the existing heap reader, three reloads and one switch to the 184 cold-wave scenario before restoring the original campaign. RSS may include shared pages more than once. Touch tests emulate a mobile browser on desktop hardware.
