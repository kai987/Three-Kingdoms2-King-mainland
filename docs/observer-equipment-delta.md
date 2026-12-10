# Officer equipment transport in complete spectator turns

The July turn took **1,648.75 ms** on the accepted development engine and **1,701.30 ms** with revision-checked officer equipment updates. The candidate added 52.55 ms (3.19%) to the pooled median. It won 1 of four paired sessions. The development branch keeps the accepted runtime.

## What changed during the experiment

The worker retained one equipment view per browser session. With the right revision and catalog it reused officers with identical person, martial, health, equipped items and ordered reserve inventory. Changed and added rows traveled as complete records. Removed IDs traveled explicitly. Rules, item definitions and unique equipment ownership traveled in each view. A fresh or stale request received a full snapshot. Loading a save or starting a campaign seeded a new snapshot.

The browser kept a private copy of each row as JSON and reconstructed a complete, independently writable roster in game order before rendering. Row detection, worker serialization, the reply, validation, reconstruction and rendering were on the timed command path. The token was local to the transport. Gameplay RNG and saved state did not contain it.

A preflight found that recruited officers can have string identifiers such as `clerk-000145`. The timed candidate validated keys against the actual game roster, including those officers. Desktop and touch probes used the normal command entry point.

## July results

| Complete turn | Control | Candidate |
| --- | ---: | ---: |
| Median | 1,648.75 ms | 1,701.30 ms |
| Mean | 1,637.80 ms | 1,667.10 ms |
| P95 and maximum | 1,814.60 ms | 1,828.20 ms |

The screen used four fresh pairs on Apple M1 Pro and Chromium 156.0.8078.4, with three restores per build in each pair. The paired session median differences (positive favors the candidate) were +21.80, -245.10, -14.40, -62.50 ms. The frozen rule required a median gain of 1.25%, a lower mean, at least three paired wins and P95 within 5% of control. Only the tail bound passed. The accepted control was 248.75 ms above 1,400 ms and 648.75 ms above one second in this run. [Protocol](benchmarks/observer-incremental-faction-planning/protocol.txt) · [All samples and paired calculations](benchmarks/observer-equipment-delta/screen.json)

During a real July command, the worker sent 3 of 992 equipment rows. Compact equipment including metadata shrank from 973,397 to 10,397 UTF-8 bytes. The actual full worker reply shrank from 5,323,212 to 4,247,127 bytes (20.2%). Every timed replay ended at save checksum `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`. These timings establish the end-to-end result. They do not isolate the relative costs of row fingerprinting, JavaScript reconstruction and run-to-run simulation latency. [Browser wire and recovery observations](benchmarks/observer-equipment-delta/wire-final-desktop.json)

## Correctness coverage and stopping point

- The July probe compared the entire equipment section with a fresh, uncached read. A stale request seeded a full snapshot. A wrong reply base or invalid removal recovered through one plain state read after one committed command.
- The focused Python and Rust-backend runs each passed 47 transport, runtime and equipment tests. The Node view-cache tests covered changed and removed records, writable view isolation, stale revisions, invalid counts, cleared caches and legacy hydration. [Python](benchmarks/observer-equipment-delta/tests-python.txt) · [Rust backend](benchmarks/observer-equipment-delta/tests-rust.txt) · [Node](benchmarks/observer-equipment-delta/tests-node.txt) · [Touch browser](benchmarks/observer-equipment-delta/wire-touch.json)
- The failed screen ended retention testing. Independent 24-replay confirmation, the four five-turn checksum/2,100-order and RNG comparison, 720-/180-turn campaigns, 27 reloads and 100-turn memory checks were not run for this prototype. The development runtime is byte-identical to the control in the Git `game` and `source` trees.

## Reproduction

Start from `caeaffe247d9570dc848a76e201e2d275b4c951c` with the repository's browser-test, Pyodide and WASM dependencies installed. Use the 227-02 seed 850501 July checkpoint, SHA-256 `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`. Build the control with `python3 -B game/build_web.py --out build/equipment-delta/control`. Apply the archived patch in a disposable checkout, verify the uncompressed patch SHA in the manifest and build again into `build/equipment-delta/candidate`. The patch includes the focused tests and the real browser wire probe. [Patch](benchmarks/observer-equipment-delta/prototype.patch.gz) · [Build and payload hashes](benchmarks/observer-equipment-delta/manifest.json) · [Checkpoint reconstruction](observer-incremental-faction-planning.md#reproduction)

Serve both exports from one loopback origin. With the checkpoint path in `SAVE`, run the following commands from the candidate checkout.

```sh
for backend in python rust; do
  MARCH_CORE_BACKEND="$backend" PYTHONPATH=source:tests python3 -B -m unittest test_remake_view_transport test_remake_browser_runtime test_remake_equipment
done
node --test tests/test_remake_view_cache.cjs
for device in desktop touch; do
  node tools/browser-tests/check-equipment-frames.mjs http://127.0.0.1:18665/candidate/ "$SAVE" "$device"
done
i=0
for build in control candidate candidate control candidate control control candidate; do
  i=$((i+1))
  node tools/browser-tests/measure-saved-turn.mjs "http://127.0.0.1:18665/$build/" "$SAVE" 3 >"screen-$i-$build.json"
done
python3 docs/benchmarks/observer-prepared-cargo-evaluation/recompute.py .
```

## Branch verification

The full workflow on [technical commit `e2308761`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/e23087610efa3a026d76b3682c09abce2252138d) passed. 34 jobs succeeded and 3 were skipped by workflow conditions. The exact-commit rebuild matched the control Python archive, WASM module and four browser transport scripts byte for byte. The archived candidate was exercised locally. [Full CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48608182091) · [Job receipts](benchmarks/observer-equipment-delta/ci.json) · [File checksums](benchmarks/observer-equipment-delta/SHA256SUMS)
