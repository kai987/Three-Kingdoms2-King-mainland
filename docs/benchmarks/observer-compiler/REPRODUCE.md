# Independent LTO and PGO builds

## Recalculate the submitted results

Run from the evidence checkout using Python 3.14.2. The analyzer requires all raw receipts and checks the indexed training profile against its captured SHA-256. It reads the [frozen schedule](protocol.txt) through the explicit constants in bench.py.

```sh
e=docs/benchmarks/observer-compiler
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/verify.py"
python3 -B "$e/analyze.py" | diff - "$e/results.json"
```

## Controls and toolchain

Use a disposable checkout of the development baseline `c7d76c221a4b1a49e0d0bd089d35826decbc88fa`. Copy this experiment directory there with a new empty raw subdirectory. Preserve the published evidence. All commands assume the repository root. Use macOS arm64, a clone-capable filesystem, the locked Playwright dependencies and Chromium 156.0.8078.4. BASE is an absolute directory with the external inputs 735.json and inputs/000.json, inputs/180.json and inputs/720.json. Their digests are in the [existing registry](../observer-negative-lane-optimization/identity.json).

Recreate the [Stage 4.2 baseline](../observer-pymalloc/REPRODUCE.md) at its application commit `d15e56eef0c43c8be90a5e08856a0f24d8786a65`, including the scripts from its evidence checkout. Stage 4.3 reused those exact A and B artifacts and B's configured CPython build tree. The game, source and crates trees are identical between these commits. Keep the same working path when switching between revisions, as the generated Makefile embeds the build directory. The compiler is the Emscripten 5.0.3 SDK's Clang 23 and llvm-profdata. Use its binaries throughout. Preserve the Stage 4.2 Pyodide 314.0.7 bridge, third-party libraries, patched Python 3.14.2 and the stock malloc configuration.

## Build the candidates

Each compilation clones B into a new scratch directory, discards the copied outputs there, and compiles all 352 CPython translation units. No flags from another experiment are added. L uses full link-time optimization. G generates profile counters for training only. P consumes their merged profile without LTO. The static libraries from the Pyodide release stay prebuilt. The LTO link also selects the SDK's LTO-compatible system libraries.

```sh
set -eu
d=build/pyodide-43
p=build/pyodide-42
e=docs/benchmarks/observer-compiler
py=build/cython-pilot/venv/bin/python
mkdir -p "$d"
for arm in L G; do
  bash "$e/compile.sh" "$arm" > "$d/$arm.log" 2>&1
  bash "$e/link.sh" "$arm" > "$d/link-$arm.log" 2>&1
  "$py" -B "$e/export.py" "$p" "$arm"
done
```

The first training build exposed a collision in the upstream post-link removal of C++ exports. The cleanup matched part of an LLVM profile symbol and broke the generated JavaScript. The final link recipe skips that cleanup for G only. The two measured candidates follow the same cleanup as B.

To reproduce the exact measured P binary, use the archived profile after verifying its hash. This path requires no retraining.

```sh
gzip -dc "$e/train.profdata.gz" > "$d/train.profdata"
shasum -a 256 "$d/train.profdata"
bash "$e/compile.sh" P > "$d/P.log" 2>&1
bash "$e/link.sh" P > "$d/link-P.log" 2>&1
"$py" -B "$e/export.py" "$p" P
```

For independent retraining, use fresh scratch paths before building P. Serve the instrumented G export at port 18705 in a separate terminal with `node docs/benchmarks/observer-pymalloc/serve.cjs build/pyodide-42/site-G 18705`. Run the following instead of unpacking the archived profile. The training driver launches a fresh worker for each new scenario with no benchmark save access. Its instrumented runtime includes startup, opening, 12 complete commands and save reads per scenario. LLVM profile bytes can change across fresh sessions. Preserve the resulting profile and its receipts together.

```sh
bash "$e/pgo.sh"
bash -c '. build/pyodide-42/env; python3 -B docs/benchmarks/observer-compiler/inspect_profile.py' > "$d/ir.json"
"$py" -B "$e/builds.py" > "$d/recreated-builds.json"
```

The inventory script writes fresh copies of training.json and train.profdata.gz into the disposable experiment directory. It compares the archive membership, compiler invocations, object formats, pyconfig.h, and file manifests. inspect_profile.py replays the exact evaluation loop compiler command with LLVM IR emission and compares its recorded function count to llvm-profdata. Only the resulting optimized interpreter and matching module glue are inserted into P. No runtime profile writer is used during acceptance.

## Browser comparisons

Serve the four static exports on loopback with the existing Stage 4.2 file server in separate terminals (A on 18701, B on 18702, L on 18703, P on 18704). For example, run `node docs/benchmarks/observer-pymalloc/serve.cjs build/pyodide-42/site-A 18701`. Wait for all listeners before starting. Preflight sessions may overlap other untimed preparation. Their startup clocks are descriptive only. Keep the timing and memory sessions serial.

```sh
sh "$e/receipts.sh" "$BASE" A B L P
"$py" -B "$e/verify.py"
"$py" -B "$e/bench.py" "$BASE"
PYTHONPATH=source MARCH_CORE_BACKEND=python "$py" -B "$e/after.py" "$BASE" "$d/other.json"
"$py" -B "$e/analyze.py"
```

The real workers first evaluate five commands per checkpoint and independently collect ordered AI traces from the same initial saves. Timing uses the existing window and single-command harnesses, with no diagnostic hook in the worker. Each five-turn session matches full canonical hydrated browser views and saves to preflight. Single-turn sessions check save identity after timing. The timer covers the public command through rendering, excluding startup, load and hashing. Nearest-rank P95 equals the maximum at 12 observations. Each candidate is screened independently. Only a qualifying candidate advances to fresh confirmation with both controls. The memory driver uses matched controls of the same length, three compact reloads, a scenario switch and restoration of the original campaign. Fault probes verify one read after a damaged committed reply, with no duplicate command.
