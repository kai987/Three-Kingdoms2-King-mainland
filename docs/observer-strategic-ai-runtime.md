# Strategic AI decisions in spectator turn 736


**The independent confirmation missed the performance gate.** Extending the existing physical forecast window reduced the initial July median by 85.15 ms, but the independent median difference was only **2.85 ms (0.17%)**. The prototype lost on mean time, session wins and maximum as well. It is archived outside the running game. The confirmation control remains **265.05 ms above 1,400 ms** and **665.05 ms above one second**.

## Complete Chromium turn latency

All sessions used the production browser command, the same 227-02 seed 850501 save and instant observer speed. Each fresh Chromium process restored the save three times. Timing started before the command and ended after validation, response handling, view reconstruction and render. Startup, restores and independent hashing were outside the interval. Both series were serial, without concurrent diagnostics, campaign tests or memory probes. [Prospective protocol](benchmarks/observer-incremental-faction-planning/protocol.txt)

| Series/build · milliseconds | Restores | Minimum | Median | Mean | P95 | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| screen / control | 12 | 1,452.50 | 1,648.25 | 1,649.65 | 1,921.30 | 1,921.30 |
| screen / candidate | 12 | 1,436.20 | 1,563.10 | 1,592.82 | 1,929.00 | 1,929.00 |
| confirm / control | 24 | 1,463.70 | 1,665.05 | 1,686.19 | 1,916.60 | 1,930.90 |
| confirm / candidate | 24 | 1,462.50 | 1,662.20 | 1,688.89 | 1,956.00 | 2,180.90 |

The four-pair screen passed the frozen median, mean, three-win and P95 criteria. Nearest-rank P95 and maximum describe one observation at that sample size. In the eight-pair confirmation, the required median gain was 1.25% (20.81 ms); the candidate gained 0.17%. Five of eight pairs favored it, below the required six. Its mean increased 2.70 ms. P95 stayed within 5%, while the maximum rose 12.95%, beyond the 10% tolerance. Every restore is included. [Screen statistics](benchmarks/observer-strategic-ai-runtime/screen.json) · [Independent confirmation](benchmarks/observer-strategic-ai-runtime/confirm.json)

| Series | Paired median savings, in chronological order, ms |
| --- | --- |
| screen | -44.40, +37.30, +96.90, +190.70 |
| confirm | -208.50, +55.60, +0.10, +276.00, +54.20, -96.30, +58.60, -131.10 |

| Median by restore position, ms | First | Second | Third | Second and third combined |
| --- | ---: | ---: | ---: | ---: |
| screen / control | 1,717.20 | 1,524.10 | 1,579.00 | 1,569.65 |
| screen / candidate | 1,681.55 | 1,475.80 | 1,563.10 | 1,509.05 |
| confirm / control | 1,799.65 | 1,559.15 | 1,633.05 | 1,610.85 |
| confirm / candidate | 1,799.15 | 1,507.75 | 1,652.05 | 1,605.15 |

Restore position is descriptive only. The gate uses all positions.

## Selection

The candidate opens the existing weather-quote window around the mode and group-size comparisons for **one adjacent attack**. The July replay exposed an asymmetry. All 206 provisioning checks in adjacent attack comparisons were for single legs without an active forecast window. The 173 rally and 42 reinforcement checks were for multi-leg trips. Their staging planner already opened the window, accounting for 1,030 and 205 scoped segment requests respectively. This made adjacent attacks a way to exercise the existing reuse mechanism without reimplementing travel or resource accounting.

Automatic equipment selection was the first alternative examined. In the initial July probe, 70 calls to `owned_for` visited 110 stored items, of which 55 belonged to the requested slot. They constructed 220 combat-stat previews and 110 replacement officer objects. The selector consumes slot and item ID, compares the equipment effect and breaks ties by ID. It ignores the before/after stat dictionaries. Its stored-item preview calls took about **1.5 ms** in that run, below the useful full-turn threshold even if all that work could disappear. Public previews and the automatic equip/buy path stayed in the control implementation. The ledger includes each actor, ordered items, eligible IDs and resulting equipment commands.

## Changed decision boundary

A forecast window starts only after checking the available army, joint-attack room and minimum strength, when grain is required and the existing army ration budget supports the campaign. It covers the existing mode order, the size loop, eligibility and funding checks, and the provision used to rank successful options. The window exits before a march can be dispatched. Legacy/unsupported cases keep the ordinary unscoped path. Route search, survivor calculations, target enumeration, supply-offer breadth, RNG and command revalidation use their existing entry points.

The window can reuse the existing physical segment quote keyed by direction, physical parts, weather, position, meal date, legal endpoint and forecast mode. It rereads the dated weather snapshot when entering each comparison. The pre-existing phase-level route cache retains eligible physical results and releases them at the normal strategy transaction boundary. The new comparison adds a context entry/exit and a temporary identity map; it creates no resource ledger or new long-lived cache. Group strength and current grain, funds and reservations continue through each quote. War-budget reuse still uses its separate fingerprint including troop strength, movements, stock, funds and held grain. A selection can still fail at authoritative dispatch.

In the control the 63 July attack comparisons invoked 216 scalar segment calculations, including nested budget work. The prototype invoked 12 and returned identical segment data, ordered scoring steps and decisions. The 204 avoided scalar calculations measure physical work. They are not a direct estimate of turn latency.

## Economic-plan callers

The profiler times `faction_economy.plan` globally and charges its time separately from enclosing decisions. The detailed native inventory is independent of browser timing. It records each plan's call site and stack, faction, phase, options, horizon, supplied inputs and memo sizes, consumed fields, previous comparable call, changed state components and wallet/development changes. Changes since the previous comparable call can include other factions or report-only state. A difference is an observation, not proof that every changed field invalidates the forecast.

| Caller | July calls | Consumer and rebuilding boundary |
| --- | ---: | --- |
| Recovery transport | 34 | Each phase owns a forecast memo and city budget, roster and economic-row memos. The next sequential order reads the new resources, personnel and commitments before ranking demand. |
| Strategic AI owner plan | 14 | Supplies an owner-level complete plan for outlooks and military/domestic decisions. Later calls hit the owner cache until a reset. The ledger records actual evictions and first use. |
| Allied donor stock | 15 | Reads donor budgets, including reserved grain, fixed consumption and the forecast-derived export floor. A bare military budget does not contain that floor. Actual aid spending revises the source inventory. |
| Cities requesting aid | 9 | Uses forecast gaps/deadlines and budget threat for shortage ordering. A later order can require live validation after a prior transfer invalidated its quote. |
| Post-aid domestic rebuild | 2 | Uses the coordinated reserves and outlook after the aid decision. |
| Faction turn close | 4 | Builds the plan used for outlook, pressure and domestic administration after follow-up transport. |
| Browser campaign view | 4 | Receives batched stationed troops and income, builds summaries and writes deliveries into its own budget records. |

All 82 calls used the nine-turn horizon. Existing monthly-schedule caching and forecast batching reduce work within plans. Recovery memos and the AI owner cache already cover different lifetimes. A lender's default plan and a coordinated recovery plan can produce different receipt and commitment accounting. The experiment preserves these distinctions and the independently writable public records.

The control ledger has 11 first observations for a faction/options/input combination and 71 subsequent comparable calls. In all 71 there was at least one difference in authoritative state. That includes unrelated changes; the component hashes do not establish that all 71 calculations were necessary. The ledger separately records actual owner-plan invalidations, per-phase successful order counts, before/after city balances, and cache coverage. Four preview plans at restore were excluded by placing this inventory inside the public observe-turn command. No stored item was an eligible improvement in the observed calls, and the automatic selector executed no equip or purchase command. [Control plan and equipment ledger](benchmarks/observer-strategic-ai-runtime/final-inventory-control.json.gz) · [Prototype ledger](benchmarks/observer-strategic-ai-runtime/final-inventory-candidate.json.gz)

| Economic-plan caller, inclusive ms | Control | Prototype |
| --- | ---: | ---: |
| StrategicAI.economy_plan | 53.7 | 56.1 |
| _run_recovery | 73.9 | 73.9 |
| aid_cities | 21.5 | 22.8 |
| allied_stocks | 18.5 | 17.9 |
| prioritize_grain.<locals>.rebuild | 4.4 | 4.6 |
| finish_faction_turn | 11.2 | 12.6 |
| CampaignSession._campaign_view | 19.2 | 20.4 |

## Strategic owner timings

The tables below use one comparable instrumented command per build. The added strategic timers are active only during strategic AI execution. Time in an inner measured operation is removed from its parent. The global economic-plan timer and transport page timers retain their established boundaries. The inclusive per-caller table above is a separate view of economic planning and should not be added to these totals. High-frequency segment calculations, combat-stat calls and dataclass replacements were counted in independent native sessions without per-helper timers in the timed builds.

| Exclusive milliseconds | Control | Prototype |
| --- | ---: | ---: |
| Queue opening and diplomatic proposals/execution | 31.9 | 33.5 |
| Objective selection, attack scheduling and departures | 22.9 | 21.7 |
| Military provisioning and war budgets | 82.2 | 86.3 |
| Reinforcement and frontline/endgame supply decisions | 20.2 | 19.2 |
| Preparation and grain priorities | 20.3 | 19.6 |
| Personnel, recruitment, allocation and training | 27.1 | 27.4 |
| Other automatic domestic decisions | 25.7 | 26.2 |
| Facility actions and stored-equipment previews | 10.6 | 9.6 |
| Treasure actions and development | 9.8 | 10.4 |
| Faction maintenance and synchronization | 53.5 | 52.9 |
| Other strategic AI | 53.3 | 61.9 |
| **Subtotal of strategic owners above** | 357.5 | 368.7 |
| Economic planning, all callers | 201.5 | 207.3 |
| Recovery transport outside page evaluation | 54.9 | 52.6 |
| Candidate page evaluation | 526.1 | 518.9 |
| Other simulation, snapshot, settlement and arrivals | 215.4 | 214.9 |
| Required validation | 100.1 | 95.9 |
| View construction (including decoration) | 111.4 | 112.6 |
| Packing, encoding, worker dispatch and fetch remainder | 69.6 | 70.4 |
| Main-thread request handling, decoding and hydration | 40.0 | 39.5 |
| Render including map | 36.6 | 37.2 |
| Other public command | 8.8 | 8.8 |
| **Complete instrumented command** | 1721.9 | 1726.8 |

Of the provisioning subtotal, the direct provisioning boundary used 75.0 ms on control and 78.7 ms on the prototype. Both ran 421 logical provisioning checks. The separate work-count trace is the basis for the 216 → 12 scalar segment count. In the two scoped profiles GC overlapped 40.3 and 42.2 ms respectively; elapsed totals already include GC. An initial discovery probe also measured shared services outside strategic AI. The comparison above uses the AI-only boundaries and includes caller attribution. No profile or trace was used as a latency sample. [Control owner timing](benchmarks/observer-strategic-ai-runtime/owners-control.json) · [Prototype owner timing](benchmarks/observer-strategic-ai-runtime/owners-candidate.json)

## Consecutive turns and correctness

| Starting turn | Control median, ms | Prototype median, ms | Change, ms | Allowed regression, ms |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 747.25 | 717.10 | -30.15 | 25.00 |
| 181 | 1,066.40 | 1,051.25 | -15.15 | 31.99 |
| 721 | 1,636.00 | 1,611.10 | -24.90 | 49.08 |
| 736 | 1,562.75 | 1,601.10 | 38.35 | 46.88 |

Each checkpoint ran five consecutive turns in each build, twice in opposite orders. The July window was slower by 38.35 ms; all four windows stayed inside the predeclared tolerance. All 40 paired browser advances had identical complete canonical view and save hashes. Across the 20 distinct turns the Rust-backed native sessions matched on all 669 candidate pages, including logical offers before truncation, ordered rejection maps, ranked alternatives, decisions, 2,100 chronological action/order entries, RNG, saves and native views. July preserved all 1,910 logical supply offers (1,470 reused), 107 chronological entries and 59,116 cumulative RNG draws. [Windows](benchmarks/observer-strategic-ai-runtime/windows.jsonl) · [Control receipts](benchmarks/observer-strategic-ai-runtime/receipts-control.jsonl.gz) · [Prototype receipts](benchmarks/observer-strategic-ai-runtime/receipts-candidate.jsonl.gz)

The changed-boundary verifier recorded the full input state hash and logical trace for each of the 63 July attack comparisons. All 1,109 recorded steps matched, including group/route availability, survivor scores, segment terms, provision results and war-budget outcomes where reached. Each comparison ended at its original state hash and RNG, and the two builds agreed on all returned options. All 63 comparisons returned no valid attack option in this turn. The native fixture covers successful scoring and dispatch separately. It compares the ordered successful options and ranking keys, budget results and state after actual dispatch, tests rejection at zero grain, then requotes after changes to gold, carried troops and published weather. [Attack trace for control](benchmarks/observer-strategic-ai-runtime/attack-control.json.gz) · [Attack trace for prototype](benchmarks/observer-strategic-ai-runtime/attack-candidate.json.gz) · [Focused fixture](benchmarks/observer-strategic-ai-runtime/attack_scope_checks.py)

The focused case and all 51 existing army-ration-budget and strategic-AI tests passed independently on the Python and Rust backends. [Python test results](benchmarks/observer-strategic-ai-runtime/tests-python.txt) · [Rust test results](benchmarks/observer-strategic-ai-runtime/tests-rust.txt)

## Lifetime and verification limits

Control recorded Pyodide linear capacity of 195.1 → 195.1 MiB and browser RSS of 1,965.4 → 2,050.6 MiB in its single scoped probe. At the sampled segment queries the largest active object index had 1 entries and the weather snapshot had up to 127 directed shapes. Prototype recorded Pyodide linear capacity of 186.5 → 186.5 MiB and browser RSS of 1,674.1 → 1,778.5 MiB in its single scoped probe. At the sampled segment queries the largest active object index had 2 entries and the weather snapshot had up to 139 directed shapes.
Both sessions released the active forecast window and strategy graph by the end of the command. These observations establish the tested lifetime, not general memory improvement. The failed independent confirmation ended retention validation. The 720-/180-turn campaigns, 27 campaign reloads, 100-turn memory sequence, candidate worker-restart and damaged-reply checks and touch-emulated candidate checks were not run. Python tracked-object counts and separate main/worker V8 heap sizes were not measured in this experiment.

## Reproduction

Start with a disposable checkout of the technical commit listed below. The reviewed control is `de38222f3496baee2dc73d63beea06b0b863e8f1`. Its accepted game source is `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`. The two measured exports have different Python archive hashes and identical WASM; the exact technical build restores the control payloads. [Build identities, inputs and hashes](benchmarks/observer-strategic-ai-runtime/manifest.json) · [Archived experimental patch](benchmarks/observer-strategic-ai-runtime/attack-window.patch.gz)

Use the project’s pinned Rust 1.93.0 toolchain with WASM target, Pyodide and Chromium. Put the 227-02 seed 850501 saves in `SAVES` under the names below. Verify the July input SHA-256 (`5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`). [Source saves and reconstruction instructions](observer-incremental-faction-planning.md#reproduction)

```sh
set -eu
d=build/strategic-owners
e=docs/benchmarks/observer-strategic-ai-runtime
npm ci --prefix tools/web-runtime --ignore-scripts
npm ci --prefix tools/browser-tests --ignore-scripts
(cd tools/browser-tests && npx playwright install chromium)
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust PYTHONPATH="$PWD/source"
for b in control candidate; do
  if [ "$b" = candidate ]; then gzip -dc "$e/attack-window.patch.gz" | git apply -; fi
  python3 -B game/build_web.py --out "$d/$b"
  python3 -B tools/campaign-checkpoints/inspect-strategic-decisions.py "$SAVES/735.json" >"$d/final-inventory-$b.json"
  python3 -B tools/campaign-checkpoints/verify-attack-quotes.py "$SAVES/735.json" >"$d/attack-$b.json"
  python3 -B tools/campaign-checkpoints/verify-recovery-planning.py "$SAVES/735.json" "$SAVES/720.json" "$SAVES/180.json" "$SAVES/000.json" --turns 5 >"$d/receipts-$b.jsonl"
done
cmp "$d/receipts-control.jsonl" "$d/receipts-candidate.jsonl"
for backend in python rust; do
  MARCH_CORE_BACKEND="$backend" PYTHONPATH=source:tests python3 -B -m unittest discover -v -s "$e" -p attack_scope_checks.py
done
```

Serve `build/strategic-owners` on loopback. Run the timing loop in a separate shell, with startup, restore and hashing at the normal command boundaries.

```sh
set -eu
base=http://127.0.0.1:18665
d=build/strategic-owners
measure() {
  stage=$1
  shift
  i=0
  for b in "$@"; do
    i=$((i+1))
    node tools/browser-tests/measure-saved-turn.mjs "$base/$b/" "$SAVES/735.json" 3 >"$d/$stage-$i-$b.json"
  done
  python3 docs/benchmarks/observer-prepared-cargo-evaluation/recompute.py "$d" --stage "$stage"
}
measure screen control candidate candidate control candidate control control candidate
# The screen passed for the measured build, advancing it to independent confirmation.
measure confirm candidate control control candidate control candidate candidate control control candidate candidate control candidate control control candidate
node tools/browser-tests/compare-supply-windows.mjs "$base/control/" "$base/candidate/" "$SAVES/735.json" "$SAVES/720.json" "$SAVES/180.json" "$SAVES/000.json"
for b in control candidate; do
  node tools/browser-tests/attribute-saved-turn.mjs "$base/$b/" "$SAVES/735.json" strategic-owners
done
```

The same [recomputation tool](benchmarks/observer-prepared-cargo-evaluation/recompute.py) accepts the committed evidence directory. Each attack trace contains separate `attack`, `pages`, `receipts` and `work` fields. The first three match across builds. The last records the physical work that changed.

## Development branch delivery

| Artifact | Git commit |
| --- | --- |
| Accepted runtime source | [`826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/826005ac29bd8c4a15cfb49075fb1fda8cff6ad6) |
| Full CI technical commit | [`34be6a36f799c65f3c6e04b1aae2987cb0995836`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/34be6a36f799c65f3c6e04b1aae2987cb0995836) |
| Measured prototype and control evidence | [`fa20dac6d72bfbc89ff3e48520927452da246d34`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/fa20dac6d72bfbc89ff3e48520927452da246d34) |

The manually requested full CI workflow on the technical commit completed successfully. 34 jobs passed and 3 were skipped by workflow conditions. It checked the retained technical tree. The archived prototype's local verification is recorded above. This report and CI receipt are a documentation-only follow-up on `codex/observer-compute-kernels`. [Workflow run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48593009979) · [Job results](benchmarks/observer-strategic-ai-runtime/ci.json) · [Evidence file checksums](benchmarks/observer-strategic-ai-runtime/SHA256SUMS)
