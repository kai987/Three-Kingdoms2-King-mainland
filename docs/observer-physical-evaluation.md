# July observer turn and supply preparation

**The subsecond gate remains open.** Four preparation and allocation experiments were screened. The regional economic batch reached the full comparison. Its restored-turn median improved in both independent batches, by 13.8 and 15.2 ms, but its mean and P95 increased both times. The confirmation plan required a repeatable benefit without a consistent tail regression. The development branch retains the reviewed simulation, new profiling and replay tools, a cross-region regression test and the isolated experimental patches. [Confirmation plan](benchmarks/observer-physical/confirmation-plan.txt) · [Evidence manifest](benchmarks/observer-physical/manifest.json).

The original host result of 1,599.0 ms is historical. The contemporary control medians were 1,534.6 and 1,592.35 ms. The best candidate batch median, 1,520.8 ms, missed the required 1,000 ms by 520.8 ms and the preferred 950 ms by 570.8 ms. None of the 96 completed July restores finished below one second.

## Complete-turn results

| Batch | Build | Replays | Minimum | Median | Mean | P95 | Maximum | Below 1,000 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First | control | 24 | 1,425.50 | 1,534.60 | 1,549.53 | 1,674.10 | 1,701.20 | 0 |
| First | economy | 24 | 1,436.60 | 1,520.80 | 1,560.12 | 1,714.10 | 1,810.30 | 0 |
| Confirmation | control | 24 | 1,431.50 | 1,592.35 | 1,600.99 | 1,850.90 | 1,888.30 | 0 |
| Confirmation | economy | 24 | 1,426.50 | 1,577.15 | 1,605.53 | 1,889.60 | 2,059.00 | 0 |

All durations are milliseconds. P95 is nearest rank. Each of the following rows pairs two fresh browser sessions on the same save, three complete restores per session. Negative deltas favor the candidate.

| Pair | First control | First candidate | Difference | Confirmation control | Confirmation candidate | Difference |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,524.4 | 1,709.9 | 185.5 | 1,525.0 | 1,551.2 | 26.2 |
| 2 | 1,528.9 | 1,518.2 | -10.7 | 1,525.7 | 1,545.8 | 20.1 |
| 3 | 1,534.8 | 1,512.8 | -22.0 | 1,588.3 | 1,510.7 | -77.6 |
| 4 | 1,550.3 | 1,544.9 | -5.4 | 1,621.5 | 1,568.2 | -53.3 |
| 5 | 1,549.7 | 1,515.3 | -34.4 | 1,595.4 | 1,538.1 | -57.3 |
| 6 | 1,547.2 | 1,522.4 | -24.8 | 1,589.3 | 1,889.6 | 300.3 |
| 7 | 1,534.4 | 1,519.2 | -15.2 | 1,606.5 | 1,586.1 | -20.4 |
| 8 | 1,523.9 | 1,511.6 | -12.3 | 1,667.9 | 1,610.7 | -57.2 |

The consecutive-window medians below use ten complete turns per build and checkpoint per batch, from two five-turn windows measured in opposite orders.

| Starting turn | First control | First candidate | Confirmation control | Confirmation candidate |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 710.1 | 709.8 | 738.0 | 715.0 |
| 181 | 1,028.4 | 1,016.4 | 1,115.5 | 1,092.5 |
| 721 | 1,538.8 | 1,530.5 | 1,599.1 | 1,605.0 |
| 736 | 1,479.2 | 1,500.5 | 1,583.0 | 1,556.8 |

## Workload and measurement

The control is `47f5661e621a0e2d56ae1d635e262204989eff19` on `codex/observer-compute-kernels`. The input is the 227-02 observer campaign, seed 850501, immediately before July turn 736. Its SHA-256 is `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`. Each browser session starts a fresh Chromium process. Each July sample restores that same checkpoint, selects instant speed, and measures one successful public observer command through validation, worker reply, complete view hydration and render. Startup, restoration and the independent post-command checksum take place outside the timed interval. Consecutive-window timings include the same command boundary. Each window also hashes the complete canonical browser view.

Builds share the same macOS host, Apple M1 Pro, pinned web runtime and loopback server. Only one benchmark browser ran at a time. The latency runs used the normal production assets without diagnostic hooks. Profiles, memory runs, native campaigns and local test runs were scheduled outside those intervals. The [web build receipts](benchmarks/observer-physical/web-builds.json) identify each exported bundle. Experimental exports carry the reviewed Git HEAD plus the specific archived source patch.

## Where time went

These are separate **instrumented Chromium** measurements. The function-only run times calls using CPython monitoring inside the actual browser worker. Exclusive time subtracts only monitored children. For an LRU-decorated routine its body timer counts misses. The line run measures inclusive elapsed time between source-line events, including any intervening calls and substantial tracing overhead. Suspended generators stop their line timer when they yield. Compare counts and timing scopes within a run. The uninstrumented full-turn trials decide retention. Two initial diagnostic attempts stopped in the measurement hook while a generator unwound. The function probe now omits generator bodies added by this optional mode, and the line probe ends its interval on yield. The corrected profiles completed with the expected save checksum. Those failed attempts produced no acceptance sample. [Function attribution](benchmarks/observer-physical/functions-control.json) · [Line attribution and cache counters](benchmarks/observer-physical/lines-control.json).

| Control operation | Calls | Function-only exclusive ms |
| --- | ---: | ---: |
| Outbound and return directed signatures | 2,884 | 9.9 |
| Canonical physical forecast lookup | 12,117 | 72 |
| Directed leg parts | 20,030 | 78 |
| Clipped geometry and rest regions | 2,171 | 44 |
| Seasonal projection loop, including daily profiles when requested | 1,800 | 85 |
| Escort seasonal meals | 1,322 | 5.6 |
| Minimum cargo search | 528 | 10.6 |
| Candidate record constructor | 694 | 2.8 |
| Deterministic allocation rank | 440 | 4.0 |
| Base military budgets | 82 | 53 |
| Economic plans | 82 | 47 |
| Monthly production and ration schedule | 1,807 | 47 |
| Pending commitment scan | 454 | 7.6 |
| City offer cache refresh / after-order invalidation | 27 / 22 | 8.6 / 0.2 |

Of 12,117 forecast lookups, 804 used the unscoped path, 9,430 found the identical quote object, 861 matched an equivalent shape, and 1,022 introduced a shape. The phase releases the object index at each quote-window exit. The largest observed object index held 370 entries and the phase shape table reached 1,022. The line probe recorded 1,442 trip keys and 763 trip hits. Building the full physical shape spanned about 99 instrumented ms on its main expression. The object lookup guard took 18 ms. The scoped forecast-result key and membership lines took 2.9 and 3.8 ms. Copying the cached result for its caller took 10.1 ms. The parts, region and reach set lines took 27.8 ms, weather marks 11.6 ms and ice descriptors 17.5 ms. Totals across these line and function runs have no additive interpretation.

The route projection LRU started empty and saw 1,409 misses with no eviction. The daily-profile LRU had 371 hits and 391 misses. The cargo projection LRU had 976 hits and 349 misses. Signing 115 regional offer tokens took 6.4 instrumented ms. The detailed source lines also cover row assembly, copy and deterministic sorting. The GC ledger attributes each collection to its innermost watched function. In the line run the largest collection occurred in the logistics view and collected 40,447 objects. Those objects may have been created much earlier. The GC ledger times collection. Python's allocated-block counter returned zero in this build, so object-construction calls and tracked-object snapshots provide the allocation evidence. Tracked-object and heap snapshots below cover retention.

## Experiments

| Isolated change | Plausible opportunity estimated from Chromium | Control → experimental screening median, ms | Outcome |
| --- | --- | ---: | --- |
| Prepare clipped physical inputs per canonical quote and published-weather snapshot | Part of the 76 ms inclusive clipping work plus weather preparation. Directed signatures alone offer under 10 ms. | 1,520.6 → 1,515.9 | Session medians split. Geometry calls fell to 1,686, while forecast lookups rose to 12,879. Excluded. |
| Reuse whole city offer pages in one plan, retaining source order | At most the approximately 71 ms exclusive page assembly, including failure bookkeeping. | 1,540.5 → 1,529.9 | Mean changed by less than 1 ms. The additional page lifetime and invalidation did not earn retention. |
| Key canonical shapes by directed leg inputs and precompute whole uncut sections | Only the portion of 20,030 part reads and 2,171 clipping calls that contributes to full route traversal. | 1,520.5 → 1,559.2 | Slower pooled median. Excluded. |
| Share agricultural factors for a region inside one synchronous city forecast batch | A portion of the 83 ms inclusive monthly-schedule work. City-specific bills and production still require calculation. | 1,547.9 → 1,526.3 | Advanced to two independent full-turn comparisons. |

The descriptor prototype bounded its table at 512 and released it with the dated physical snapshot. It cached geometry, published weather and options only. The old [checkpoint projection experiment](benchmarks/experiments/physical-checkpoint-forecast.patch) cached computed segment outcomes including unrounded accumulators. The extra lookups had previously cost 6.15 ms at the full-turn median. Both new physical experiments kept the scalar projection, rounding, rest meals, dated departures, bounded horizon and cargo deductions intact. Source-major procurement remained outside the runtime.

The economic experiment owns a temporary region table inside a single `_forecast_batch` call. Its size is bounded by the number of climate regions represented in that batch. Each region supplies the two multipliers for the exact forecast dates. A subsequent order gets a fresh table, including after a failed compound order. City development, garrison, payroll, gold, booked grain, dated arrivals and reserved stock continue through the existing live inputs. The two multiplier functions each avoided 4,149 calls in the diagnostic replay. The measured monthly-schedule exclusive time went from 47.4 to 32.8 ms. No data is added to saves. [Economic diagnostic](benchmarks/observer-physical/functions-economy.json).

### What can change between two orders

| Input | When the value changes | Where it is reread |
| --- | --- | --- |
| Roster, absent soldiers, health, staff availability, pay and ruler | Assignment, departure, casualty, personnel or leader change | Base military budgets. The recovery scheduler drops both endpoint roster and budget entries after known orders. An unknown or failed compound action clears the scheduler memo. |
| Stocks, receiving room, books, quotas and accessible personnel | Purchase, payment, recruitment or dispatch | Source and receiving city offer checks and the authoritative command. A route quote grants no permission to spend. |
| Agricultural income | Development, facilities, city scale, harvest, calendar and agricultural ledger | Per-city production basis and monthly schedule. Only date/region multipliers in one synchronous batch were shared in the experiment. |
| Military minimums, threat and fronts | Troop movements, ownership and diplomacy | Base budget threat/front flags and actual garrison. Forecasts also read the current stock and next ration installment. |
| Future receipts, payroll and commitments | Arrival, reservation, reroute, cancellation, city order or dock transfer | The economy plan rebuilds dated flows and held amounts, including pre-meal dock receipts. A changed receipt date can change the first unpaid meal with the same total inbound grain. |

The batch table contains no mutable personnel, balance, market or reservation rows. A phase-level price, route, income or budget cache has a different lifetime and continues to use its existing validity checks. Recovery after a committed worker command reads the authoritative state. Replaying the command would spend resources or advance the turn twice.

## Correctness and experiment isolation

The twenty native turn receipts agreed byte for byte across the four saves, including all 2,100 chronological order/action entries, candidate decisions and rejections, RNG state and draw count, native views, final saves and convoy effects. July considered all 1,910 logical offers. Both sets of consecutive browser windows compared the complete reconstructed views and exported saves after every command. The data verifier also matches these browser saves to the native receipts for the corresponding turn.

Both natural campaign runs matched on every streamed receipt. The 720-turn 227-02 run completed all 21 reload checks with final save `e4dcc124c8b4576771e3fde39898c6642343e2bd56158a8b02dd548dbf1621f9`. The 180-turn 184-02 exceptional-winter run completed all six reload checks with final save `0a8916ab29e381d355618063ddb8dfc996b6e3775b8abdc41d54db34ca4b14f4`. Each control and candidate stream is archived separately. The evidence verifier recomputes the results and the strict subsecond check exits unsuccessfully as expected. [Recomputed results](benchmarks/observer-physical/results.json).

The two physical prototypes produced identical streams of **321** oracle records on the real July catalog. Land, river, sea and freezable river routes were traversed in both directions across two checkpoints. Thirty-two samples reported an actual current closure under the controlled ice state. Daily profiles extended to 102 meals. The final record reached the bounded horizon. The common uncompressed stream SHA-256 is `b440d54813f9f8bb235eac0a1c350bb15d81b7ef718d7d90bcee2333d0385f27`. These are controlled projection tests. The campaign comparisons below exercise natural weather and real orders.

The regional experiment's focused test verified one calculation per forecast month and region in a warmed batch, then forced a same-calendar change and compared each city with the scalar oracle. The archived candidate test applies to the reviewed baseline with the economic patch. The retained regression exercises a change in only one region and verifies exactly which city schedules are rebuilt, plus the resulting forecasts against independent city calculations. The focused transport and winter suites ran on both builds with both backends. Each ran 54 tests with Rust and 54 with Python, including two native-only skips on Python. The Rust crate, formatting, pinned WASM build, 66 Node tests and 24,689 Python/WASM reference vectors also passed locally.

Desktop and touch recovery probes injected missing personnel, obsolete data and unknown packet versions after a committed command. Each failure sent one command and one authoritative read, advanced one turn and produced the expected save. The unmodified transfer sent one command and zero recovery reads. Both worker restarts restored the compact save and reproduced the following turn. [Desktop recovery](benchmarks/observer-physical/recovery-desktop.json) · [Chromium touch emulation](benchmarks/observer-physical/recovery-touch.json).

## Memory and recovery

The desktop series ran 100 consecutive public observer turns in a new process per build. It then exported, reloaded three times, switched scenarios and restored the original. The main and worker V8 isolates were measured separately with CDP `Runtime.getHeapUsage.usedSize`. Python counts are GC-tracked objects at the sample instant. Pyodide linear memory measures the byte capacity of the WASM buffer. The worker can retain a grown buffer after objects are freed. These quantities are neither equivalent nor additive.

| Desktop milestone | RSS control / candidate MiB | Main V8 used MiB | Worker V8 used MiB | Pyodide linear MiB | GC-tracked Python objects |
| --- | ---: | ---: | ---: | ---: | ---: |
| Restored July save | 1,954 / 1,936 | 66.9 / 71.5 | 20.4 / 20.4 | 195.1 / 195.1 | 378,354 / 378,354 |
| Immediately after turn 100 | 2,089 / 1,614 | 103.6 / 70.7 | 7.7 / 8.0 | 281.0 / 234.1 | 744,916 / 626,759 |
| After third reload | 2,156 / 1,739 | 75.5 / 130.5 | 14.6 / 14.6 | 281.0 / 234.1 | 685,587 / 697,021 |
| Switched to 184-02 | 2,135 / 1,788 | 50.7 / 148.5 | 14.7 / 14.7 | 281.0 / 234.1 | 688,156 / 699,590 |
| Original save restored | 2,193 / 1,867 | 78.5 / 163.8 | 15.5 / 8.1 | 281.0 / 281.0 | 711,576 / 723,010 |

Peak aggregate RSS sampled during commands was 2,125 / 2,100 MiB. Across milestone samples, main-isolate V8 used-heap peaks were 121.8 / 163.8 MiB and worker peaks were 21.1 / 21.8 MiB. Python tracked-object peaks were 902,595 / 843,960. Pyodide linear capacity peaked at 281.0 MiB in both runs. Reload/switch milestones are reported separately. RSS sums Chromium processes and may count shared pages more than once. The existing route, normal-rate and conditional-rate LRUs reached 4,096, 6,144 and 8,192 entries on both builds and stayed full across the scenario switches. The economic experiment introduces no cross-turn cache. The lower candidate turn-100 RSS coexisted with a larger main V8 heap after switching back. A single sequence per build cannot attribute allocator high-water behavior to this patch. No forced collection was used. V8 object counts and the origin of every retained Python object were not measured.

Every sampled transfer returned a detached sender buffer. The public save checksum was checked after restoring the original scenario. The touch series uses Chromium mobile emulation for three turns, including reloads and scenario switching. Its times and memory measurements apply to this desktop host.

## Physical projection batch boundary

A separate Chromium worker captured all 1,800 numerical inputs and their reference outputs, including 391 daily profiles. Inside the normal engine the measured scalar loop took 72.8 ms with only the capture wrapper's outer clock. The diagnostic then grouped the captured geometries, weather tables and ice tables using per-packet identities. It encoded those actual values with the existing Python JSON ABI and crossed the production JS/WASM bridge. The Rust request parser read the entire payload. An empty city-forecast batch accepted the additional fields and returned an empty result. A separate Python decode used the recorded, correctly sized oracle results. This probe measures transport costs and omits Rust projection arithmetic, numeric-result encoding and the full WASM output copy. Its times provide a favorable bound for this ABI. [Raw trials](benchmarks/observer-physical/physical-wire.json).

| Packet size | Calls | Input bytes | Group ms | Python encode ms | JS/WASM parse and empty reply ms | Oracle output decode ms | Median complete measured overhead ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,800 | 1,841,200 | 5.5 | 44.1 | 24.0 | 6.0 | 79.9 |
| 32, offline | 57 | 1,678,800 | 2.8 | 30.7 | 11.3 | 2.0 | 47.2 |

Per-column medians and the median of the complete trial totals are computed separately. The 32-wide experiment groups a completed trace retrospectively. In the engine the ordinary return departure needs the ordinary outward result, and a conservative return may need a later departure date. An intervening order can also change the legal choice. Grouping the completed trace therefore overestimates the attainable batch width. Even with this advantage only 25.6 ms separates the measured boundary cost from the whole scalar loop. An integrated JSON/WASM numerical kernel lacked a credible margin to address the remaining turn time.

## Reproduction

Use the repository root as the current directory. Restore the four benchmark saves from their existing checkpoint archive. The evidence manifest identifies the exact bytes. Local test text logs normalize host paths and trailing blank lines. The private save inputs are not duplicated here. For each experimental export start with the reviewed control, apply exactly one decompressed patch from the evidence directory, then run `python3 -B game/build_web.py --out BUILD_DIR`. Serve each export on loopback. The uppercase arguments below stand for those local URLs and input paths.

```sh
python3 -B tools/campaign-checkpoints/verify-observer-physical.py docs/benchmarks/observer-physical
python3 -B tools/campaign-checkpoints/verify-observer-physical.py docs/benchmarks/observer-physical --require-subsecond

node tools/browser-tests/measure-saved-turn.mjs LOCAL_URL JULY_SAVE 3
node tools/browser-tests/compare-supply-windows.mjs CONTROL_URL CANDIDATE_URL JULY_SAVE TURN721 TURN181 OPENING
node tools/browser-tests/attribute-saved-turn.mjs LOCAL_URL JULY_SAVE physical-functions
node tools/browser-tests/attribute-saved-turn.mjs LOCAL_URL JULY_SAVE physical
node tools/browser-tests/attribute-saved-turn.mjs LOCAL_URL JULY_SAVE physical-wire
node tools/browser-tests/measure-supply-memory.mjs LOCAL_URL JULY_SAVE OTHER_SCENARIO desktop 100
node tools/browser-tests/measure-supply-memory.mjs LOCAL_URL JULY_SAVE OTHER_SCENARIO touch 3
node tools/browser-tests/smoke-supply-view.mjs LOCAL_URL JULY_SAVE desktop
node tools/browser-tests/smoke-supply-view.mjs LOCAL_URL JULY_SAVE touch

export MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 PYTHONPATH=source
python3 -B tools/campaign-checkpoints/compare_supply_offers.py JULY_SAVE TURN721 TURN181 OPENING
python3 -B tools/campaign-checkpoints/compare-observer-years.py OPENING --turns 720
python3 -B tools/campaign-checkpoints/compare-observer-years.py game/data/campaigns/184-02.json --opening-options docs/benchmarks/experiments/observer-cold-opening.json --turns 180
python3 -B tools/campaign-checkpoints/compare-seasonal-projections.py JULY_SAVE
```

Run the three-restore command once per session. With A as control and B as the economic experiment, the first 16-session order was `ABBA BAAB BAAB ABBA`. The confirmation used `BAAB ABBA ABBA BAAB`. Repeat the full four-window command once per batch. Both runs restore before each independent window and reverse the order for its second pair. Retain every completed sample, including the slowest. Compare the native streamed receipts byte for byte. The projection oracle emits complete ordinary and conservative results, per-day meals, multiple cargo remainders, both directions, partial positions, stops, changed ice, dated departures and horizon exhaustion.

### Exact workflow measurement

Dispatch `remake.yml` with `force_full=true` on the development branch and use its final completed run ID. Retrieve run metadata and all job pages, and use the shared workflow file at the same SHA.

```sh
gh api "repos/kai987/Three-Kingdoms2-King-mainland/actions/runs/$RUN_ID" > run.json
gh api --paginate --slurp "repos/kai987/Three-Kingdoms2-King-mainland/actions/runs/$RUN_ID/jobs?per_page=100" > jobs.json
git show "$SHA:.github/workflows/web-checks.yml" > workflow.yml
python3 tools/ci/observer-workflow-time.py run.json jobs.json workflow.yml "$SHA"
```

Workflow elapsed is the interval from run start to the terminal update. Summed successful-job durations include setup, builds, tests and post steps, and therefore exceed elapsed time on parallel runners. The script lists every successful step, sums explicitly identified test and verification steps, and reports mixed build/test steps separately. Actions exposes step timestamps at one-second resolution. Each job records its start offset and its delay after the last executed declared prerequisite completed. Capacity limits, matrix limits and runner acquisition can all contribute to that delay. The last prerequisite is the gate dependency whose completion timestamp was latest.

The reviewed control ran for 1,051 seconds. Successful jobs totaled 13,627 seconds, named test steps 11,969 seconds, and mixed steps another 412 seconds. Its longest measured post-dependency delay was 557 seconds for Python campaign shard 6. Touch Chromium shard 1 was the final prerequisite. The [prior workflow measurements](benchmarks/observer-physical/prior-timing.json) can be recomputed from the [reviewed control run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48525603424). Compare the development head independently of the browser latency results.
