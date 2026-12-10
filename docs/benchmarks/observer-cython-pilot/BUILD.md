# Reproducing the browser supply compilation pilot

Start from the control commit in [freeze.json](freeze.json). Use a disposable checkout. The three original game modules are copied into a temporary package. The ordinary Python classes, rule code, Rust ABI, runtime lock, browser wire protocol and save format come from that checkout. The wheel contains only extensions and packaging metadata.

## Cross-build on macOS arm64

The measured host used CPython 3.14.2 to run Cython 3.3.2, pyodide-build 0.39.4, setuptools 80.9.0 and wheel 0.48.0. The browser ran CPython 3.14.2 on Pyodide 314.0.7 with wasm32-emscripten, Emscripten 5.0.3 and ABI 2026_0. The SDK checkout and module source SHA-256 values are in the freeze manifest. The SDK emits WebAssembly C extensions with the platform’s exception/unwinding flags. [Extension build tutorial](https://pyodide-build.readthedocs.io/en/stable/tutorials/c-extension.html) · [314 ABI](https://pyodide.org/en/314.0.7/development/abi/314.html) · [Loading custom code](https://pyodide.org/en/314.0.7/usage/loading-custom-python-code.html)

Run the following from the repository root in Bash with Git and uv installed. Copy this evidence directory into the control checkout for the build recipe.

```bash
set -eu
d="$PWD/build/cython-pilot"
e="$PWD/docs/benchmarks/observer-cython-pilot"
mkdir -p "$d"
uv venv --python 3.14.2 "$d/venv"
uv pip install --python "$d/venv/bin/python" cython==3.3.2 pyodide-build==0.39.4 setuptools==80.9.0 wheel==0.48.0
git clone https://github.com/emscripten-core/emsdk.git "$d/emsdk"
git -C "$d/emsdk" checkout f580e3025763bdeb407f70e933bf17c51bdc9c1f
"$d/emsdk/emsdk" install 5.0.3
"$d/emsdk/emsdk" activate 5.0.3
source "$d/emsdk/emsdk_env.sh"
export PATH="$d/venv/bin:$PATH"
export PYODIDE_XBUILDENV_PATH="$d/xenv"
pyodide xbuildenv install 314.0.7
sh "$e/build-wheel.sh" "$d/pkg"
```

Build the control export before applying the archived loader patch. Apply it with `gzip -dc "$e/loader.patch.gz" | git apply -`. Use the measured wheel and its SHA to reproduce the candidate. Fresh wheel packaging can include new ZIP timestamps. The game’s deterministic Python bundle stores the extension bytes using fixed timestamps and checks the combined asset against the existing 4 MiB download limit. The worker verifies the bundle and each selected binary and checks the loaded module origin before creating the game session. A configured binary failing any of those checks stops startup.

Install the repository’s normal web-runtime/browser npm dependencies, Chromium and Rust/WASM build prerequisites. Generate separate exports with `python3 -B game/build_web.py --out "$d/control"` and, in the candidate checkout, `python3 -B game/build_web.py --out "$d/candidate" --supply-wheel "$wheel"` where `wheel` is the absolute path to the measured wheel. Serve the two directories from one loopback origin with the correct JavaScript and WASM MIME types. The script below uses port 18665 and the 227-02 seed 850501 checkpoint specified in the manifest. [Checkpoint reconstruction](../../observer-incremental-faction-planning.md#reproduction)

```bash
for build in control candidate; do
  for mode in short fixtures context startup; do
    node "$e/check-browser.mjs" "http://127.0.0.1:18665/$build/" "$SAVE" "$mode" "$d/$mode-$build.json"
  done
done
i=0
for build in control candidate candidate control candidate control control candidate; do
  i=$((i+1))
  node tools/browser-tests/measure-saved-turn.mjs "http://127.0.0.1:18665/$build/" "$SAVE" 3 >"$d/screen-$i-$build.json"
done
python3 docs/benchmarks/observer-prepared-cargo-evaluation/recompute.py "$d"
```

The diagnostic script exposes its worker hooks only in intercepted loopback test responses. `short` reuses the existing page/offer observer in the actual worker and separately hashes the complete reconstructed application view. `fixtures` runs accounting and error paths in that same interpreter. `startup` measures one fresh load and reports Wasm linear-memory bytes and Python tracked-object counts. Timing uses the unmodified public command harness in a separate browser process. See the [prospective screen, confirmation and stopping rules](../observer-incremental-faction-planning/protocol.txt).
