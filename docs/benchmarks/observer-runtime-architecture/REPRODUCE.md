# Reproducing the architecture comparison

From the repository root, verify the submitted measurements without building the game:

```sh
e=docs/benchmarks/observer-runtime-architecture
python3 -B "$e/analyze.py" | diff - "$e/analysis.json"
(cd "$e" && shasum -a 256 -c SHA256SUMS)
```

The analyzer compares each saved response by restore position, the complete July semantic receipts, rollback results, local-game responses, identical control asset hashes and the original performance rubric. Raw ABI replay checks each response byte for byte when collected.

## Fresh runs

Use a clean checkout of the measured control in baseline.json with the evidence directory available at its repository-relative path. Follow the [checkpoint reconstruction instructions](../../observer-incremental-faction-planning.md#reproduction) to obtain four byte-identical saves. Provide a directory containing 000.json, 180.json, 720.json and 735.json. Match baseline.json input SHA-256 values before starting. Install the repository-pinned Playwright Chromium and Pyodide dependencies and build the pinned Rust artifacts as in that guide. Supply an arm64 native CPython 3.14.2 executable in NATIVE_PYTHON. The native RSS and dylib reporting in this harness target macOS.

Set SAVES and NATIVE_PYTHON to absolute paths. In a fresh output directory, build and serve the static export using a loopback-only static server:

```sh
e=docs/benchmarks/observer-runtime-architecture
d=build/runtime-architecture
url=http://127.0.0.1:18665/control/
mkdir -p "$d"
python3 -B game/build_web.py --out "$d/control" > "$d/control-build.json"
python3 -m http.server 18665 --bind 127.0.0.1 --directory "$d"
```

The measurement used a Node static file server with Content-Length and correct MIME types, without response compression. The Python command serves equivalent static files. In another terminal from the same checkout, set the same variables. Use a fresh process for each command. Keep the three restores in a process together and collect the matrices serially.

```sh
set -eu
j="$SAVES/735.json"
sh "$e/host.sh" > "$d/host-before.txt"
i=0
for label in control candidate candidate control candidate control control candidate; do
  i=$((i+1))
  node tools/browser-tests/measure-saved-turn.mjs "$url" "$j" 3 > "$d/screen-$i-$label.json"
done
python3 -B docs/benchmarks/observer-prepared-cargo-evaluation/recompute.py "$d" > "$d/aa.json"
block() {
  mode=$1 index=$2 turn=$3
  shift 3
  file=$(printf '%s/%03d.json' "$SAVES" "$((turn-1))")
  for cfg do
    out="$d/$mode-$turn-$index-$cfg.json"
    case "$cfg" in
      A|B) node "$e/browser.mjs" "$url" "$file" "$cfg" "$mode" "$out" ;;
      C|D) PYTHONHASHSEED=0 "$NATIVE_PYTHON" -B "$e/native.py" "$cfg" "$file" "$mode" "$out" ;;
    esac
  done
}
block timing 1 736 A B C D
block timing 2 736 D C B A
block timing 1 1 B C D A
block timing 1 181 C D A B
block timing 1 721 D A B C
block phases 1 736 A B C D
block receipts 1 736 A B C D
i=0
for label in static local local static; do
  i=$((i+1))
  out="$d/local-$i-$label.json"
  case "$label" in
    static) node tools/browser-tests/measure-saved-turn.mjs "$url" "$j" 3 > "$out" ;;
    local) node "$e/local-reference.mjs" "$NATIVE_PYTHON" "$j" timing "$out" ;;
  esac
done
node "$e/local-reference.mjs" "$NATIVE_PYTHON" "$j" details "$d/local-details.json"
sh "$e/host.sh" > "$d/host-after.txt"
for cfg in A B; do node "$e/browser.mjs" "$url" "$j" "$cfg" integrity "$d/integrity-$cfg.json"; done
for cfg in C D; do PYTHONHASHSEED=0 "$NATIVE_PYTHON" -B "$e/native.py" "$cfg" "$j" integrity "$d/integrity-$cfg.json"; done
node "$e/same-requests.mjs" "$url" "$j" "$d"
for n in 1 2 3; do PYTHONPATH=source "$NATIVE_PYTHON" -B "$e/same_requests.py" "$d/trace-private.json" > "$d/matched-native-$n.json"; done
cp "$e/baseline.json" "$d/baseline.json"
python3 -B "$e/analyze.py" "$d" > "$d/analysis.json"
```

The export embeds its Git revision. When reproducing on a later evidence-only commit, compare game source, Python bundle, WASM and UI asset hashes first. The manifest and export identity include build metadata. The local game uses the existing loopback launcher from game/serve.py with an ephemeral port and its normal full JSON endpoint. Private request traces and input saves stay in scratch. The committed stream contains byte counts and SHA-256 digests.
