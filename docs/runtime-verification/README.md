# Spectator performance and runtime properties

The baseline is `1ca67786805720b3aa733db61fb5237e5fc92cec`. Two no-wait spectator replays use public or generated game states. Both builds used the same saves and game settings. Each browser build processed seven different turns per scenario twice, in fresh Chromium contexts on the same Apple M1 Pro. Times below use the uninstrumented controls. Percentiles describe these samples only. The largest sample is the empirical P95 at this sample size.

| Workload | Original median | Revised median | Speedup | Original → revised P95 |
| --- | ---: | ---: | ---: | ---: |
| Yellow Turban, start at turn 1 | 648.8 ms | 593.5 ms | 1.09× | 898.0 → 797.8 ms |
| Chibi, start at turn 44 | 1,136.3 ms | 1,032.8 ms | 1.10× | 1,435.1 → 1,327.8 ms |

A separate native Rust-backed campaign command replay used one seven-turn run per build. Its median process CPU time went from 356.5 to 299.7 ms in Yellow Turban and from 823.4 to 550.9 ms in Chibi. It excludes rendering and is a different workload. The local battlefield first-step kernel was 1.8× faster on an adjacent target, 20.6× faster crossing an open field, 18.1× faster crossing a castle and 12.0× faster with the board split by blockers. Those kernel times use seven batches of 500 identical queries per case.

All 14 distinct browser turn-end save and hydrated-view checksums matched the baseline on both repetitions. The native comparisons also matched per turn. Whole-turn 100× would require about 6.5 and 11.4 ms respectively. The original browser render alone took about 29 and 33 ms per turn at the median.

[Raw control timings and per-turn checksums](benchmarks.json)

## What changed

- Battle movement expands a 160-bit frontier over open squares. Living blockers are read for each move. The three fixed wall masks can be reused.
- Supply searches within a winter AI phase reuse priced route directions and adjacency. The graph identity, current month, weather tick and effective road set delimit reuse. Ownership and transit permission are checked again on each search. The native bridge sends single-edge endpoints instead of all city coordinates. The map view shares the friendly-route search with supply planning.
- Server asset indexing uses one manifest walker for four battle-art families. File eligibility, manifest limits, MIME types and per-family fallback are still checked by the callers' tests.
- Three baseline failures have executable witnesses. A one-shot iterator lost all supply quotes on its second traversal. A warm browser catalog omitted a newly set retirement reason. A river could freeze between two saves with the same month and tick while the UI continued to show the old route. Catalog rule values that depend on the loaded campaign are also transmitted with current data.

## Size and historical coverage

The baseline contains 216,398 physical lines across tracked Python, JavaScript, TypeScript, Rust, CSS, HTML, shell and SQL files (`.py .js .mjs .cjs .ts .tsx .rs .css .html .sh .sql`). This includes 73,428 lines in tests and 71,527 in tools. The target would be 108,199 lines. The revised count is 216,718. The combined game, engine and Rust directories shrank by 52 lines. New regression and proof code increased the overall count by 320 lines. No test suite or historical replay was removed to reduce the count.

The baseline has 829 reachable commits, including 681 non-merge commits. The index covers all 46 non-merge commits whose subjects begin with fix, correct, repair, prevent, avoid or restore. Eleven have a named behavior exercised by the new properties. The index records test files touched by the original commit separately from new property coverage. A commit can contain several fixes. A blank property cell means coverage was not established here. Fixes inside feature commits, earlier unpublished changes and defects handled outside Git have no complete catalog.

[Historical fix and property index](fix-index.tsv)

## Proofs and counterexamples

1. Z3 executed the production neighbor operator on a symbolic board and compared it with independent coordinate-by-coordinate orthogonal adjacency. The disequality is unsatisfiable for all 2¹⁶⁰ masks. A 177-bit expression models the nonnegative Python intermediate shifts without truncating any reachable high bit.
2. For a fixed snapshot, let the initial frontier be the legal goal cells. Expanding neighbors and subtracting visited cells gives exactly the cells at distance one greater by induction. The first frontier intersecting the source's legal neighbors therefore contains precisely the shortest first steps. Within that layer the initial axis preference selects the same first move as forward FIFO search. Each nonempty frontier visits at least one new square, so the search terminates on a 160-square board. This argument assumes unit costs, orthogonal movement, and fixed occupancy during one step. A separate scalar forward search checked both the chosen step and the rest of the state on 600 generated boards.
3. Z3 executed the production cargo-loss arithmetic with symbolic integer division, remainder and minimum. For nonnegative stock, a weight from zero through the loss scale, and a carried remainder in range, it proved the loss never exceeds stock, the new remainder is in range, and the charged loss plus remainder accounts exactly for the weighted charge. This proof covers one accounting operation. Routes, timing and the sources of inputs have separate tests.
4. Exhaustion of the 513 supported city counts across three command-book schemas proves monotonicity and the schema-specific ceiling. Both 40-book schemas first reach their ceiling at 42 cities.
5. Individual troop allocations need not be monotone when an army's survival ratio increases. For squads of 1, 3 and 3, the real allocator returns 1, 1 and 1 at 3/7 and 0, 2 and 2 at 4/7. The whole-army floor and each squad's rounding quota hold in both cases. The suite exhausts 2,816 small allocations per backend.

The tests also generate 1,600 battle-day transitions with recasts and duplicate day processing, 100 supply receipt histories, 80 historic return-quote inputs, repeated catalog derivations, and single-field faults against independent frozen decisions in all 29 openings. These have explicit input domains. This work does not establish a complete specification of the game or universal equivalence of every UI interaction or saved campaign.

## Reproduction

Run from the repository root. The solver is a pinned, optional tool dependency.

```sh
uv run tools/verification/prove_runtime_invariants.py
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
PYTHONPATH=source:tests MARCH_CORE_BACKEND=python python3 -B -m unittest test_remake_runtime_properties test_remake_supply_route_batch test_remake_view_transport
PYTHONPATH=source:tests MARCH_CORE_BACKEND=rust python3 -B -m unittest test_remake_runtime_properties test_remake_supply_route_batch test_remake_view_transport
node tests/march_wasm_parity.cjs
```

For the browser replay build each revision with `game/build_web.py`, serve its output with `tests/browser_static_server.mjs`, then run `node tools/browser-tests/profile-observer.mjs --decisions LOCAL_URL 7 yellow1.json chibi44.json`. Compare `control_ms`, `save_checksums` and `view_checksums`. Produce the Yellow Turban input with `Campaign(Catalog(Path('game/data/campaigns/184-02.json')), record_journal=False)`, issue `new` with faction `observer`, seed 2026 and revision 0, then write `json.dumps(game.export_save(), ensure_ascii=False)` as UTF-8 without a trailing newline. The Chibi input is the decompressed public archive blob at `a8d935050de4237f5f24fd1b0c1520daef479b0f:validation/v30910/raw/history/adjacent/turn-44.json.gz`. Both input hashes are in the timings file.
