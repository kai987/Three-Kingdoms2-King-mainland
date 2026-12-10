# Regional supply decisions and CI shard calibration

The shipping simulation comes from `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`. This study started from the clean development branch at `ca284472108708311d43eb6d80fb2b2bb9bcdfa4`. The retained changes are CI scheduling data, shard weights and measurement tools. The executable pricing prototype is available only by explicitly installing it into a separate test export. The production source, assets, rule defaults, and native crate trees match the reviewed baseline.

## Complete browser turns

**July turn 736 remains above the one-second gate.** In the corrected experiment the pooled median improved by 18.45 ms. The slowest completed sample rose by 4.5 ms. That missed the [screening rule](benchmarks/observer-supply-scheduling/screen-plan.txt), so we excluded the component and stopped before the 24-per-build confirmation, consecutive windows and natural campaign acceptance. The earlier archived prototypes also remain experimental.

| July screen, milliseconds | Restores | Minimum | Median | Mean | Nearest-rank P95 | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reviewed runtime | 12 | 1,457.2 | 1,579.70 | 1,593.73 | 1,750.0 | 1,750.0 |
| Regional decision prototype | 12 | 1,460.8 | 1,561.25 | 1,584.10 | 1,754.5 | 1,754.5 |

At this sample size P95 and maximum are the same observation. The difference does not establish a persistent tail penalty. Session median pairs, in run order, were 1,565.8/1,582.9, 1,580.3/1,553.2, 1,579.1/1,569.3 and 1,591.2/1,533.4. Every sample restored the same save in Chromium 156.0.8078.4 on the same Apple M1 Pro. The counterbalanced order was AB, BA, BA, AB. The normal public command, validation, delivery, reconstructed view and render were timed. Startup, restore and independent save hashing were outside the interval. The reviewed runtime's median missed 1,000 ms by 579.70 ms and 950 ms by 629.70 ms. Changes to CI estimates have no effect on this runtime.

## Computation boundary

A single actual call to `regional_procurement.Planner.options` can consider several legal sources and modes for one target before an order commits. The scheduler's `Pass._city_routes` supplies the prepared sources, target demand and protected round-trip callback. General market callers also use this planner. Manual orders, trading and calls without prepared source lanes continue through the original function. Local buying, granary offers and final cross-channel allocation are outside the proposed boundary.

In a separate instrumented control turn, 83 active city-route enumerations took **439.9 ms** inside a **1,692.2 ms** complete command. This timer stops when a generator yields to its caller. Across the turn, 330 regional calls took **163.7 ms**. Of these, the 311 calls supplied with prepared scheduler lanes took **140.1 ms**. The 19 other calls took 23.6 ms and kept the general planner. Across the regional calls the directed route book used 2.1 ms, legal mode selection 14.8 ms, dated outward/return escort meals 29.3 ms, the coordination callback 74.8 ms, and the capacity/cargo/landed-price block 8.9 ms. The regional and city-enumeration measurements overlap. The 140.1 ms for prepared calls is an optimistic ceiling even if that complete planner path were free. The entire measured parent would still leave more than a second in that instrumented replay. [Control probe](benchmarks/observer-supply-scheduling/final-supply-boundary.json).

**One online decision packet.** The prototype first qualifies donors and legal directed alternatives in the current state. It encodes indices for both directions and the current stock, market amount and receiving room. A decision-local arena keeps the physical catalog, source policy, escort identity, prices and read-only route objects accessible in the existing worker. The component evaluates the outward meal before dating the return, including the separate conservative return date used by the quota callback. It stages eligible price calculations and emits accepted rows, rejections and deterministic ranks before handing control back to the scheduler. A small worker-JavaScript kernel applies actual daily cargo debits with carried remainders, ordered hazards, receiving and loading limits, the first sufficient gross shipment, payment and rounded landed cost. It borrows typed views into Pyodide memory synchronously. The Python forecast, access checks, quote signing and final ordering remain the reference implementations. Moving the whole 163.7 ms into a native component would require a separate implementation of those policies and sharing or revalidating physical forecasts already used by ordinary and granary lanes.

The size run saw 130 decisions reaching the donor loop, with 463 qualified donors and 1,226 route references summed over their lifetimes. The wide numeric inputs occupied **41,840 bytes** in total. A separate serialization of the referenced routes and source resource rows would have required **4,196,866 and 307,093 bytes** respectively across these decisions. The reference sizes illustrate the cost of copying instead of borrowing. A standalone native implementation would also need catalog, climate and demand contracts. The largest single decision had 13 donors and 42 routes. The price component executed **116 real online batches containing 541 rows**, with 43,532 input bytes and 10,820 output bytes in total. The largest batch had 23 rows. Full regional replies including quote details measured 156,262 UTF-8 bytes over all calls. These groups are formed from available inputs at the decision point, without grouping the finished trace retrospectively. [Size and memory probe](benchmarks/observer-supply-scheduling/final-supply-boundary-batch-size.json).

| Integrated instrumented cost | July ms |
| --- | ---: |
| Construct wide packet / reconstruct donor and directed-mode rows | 1.5 / 1.7 |
| Prepare live balances, capacity, daily cargo weights and hazards | 2.6 |
| Construct price packet and retain row metadata / allocate output | 2.1 / 0.2 |
| Complete Pyodide-to-JS call, including borrowed views, computation and direct output writes | 6.3 |
| Reconstruct returned integers / release decision and price inputs | 0.7 / 0.4 |
| Complete regional calls, including Python physics, ranks, token and reply assembly | 172.8 |

Within the 6.3 ms call, worker clocks recorded 2.7 ms acquiring views, 1.3 ms computing and 0.3 ms releasing them. Direct writes to the shared result buffer were below timer resolution in this replay. The remainder includes crossings and wrapper overhead. Results require no separately encoded JSON at that boundary. The prepared-call subtotal increased from 140.1 to 147.0 ms. The total across all regional callers increased from 163.7 to 172.8 ms. The small calculation kernel can displace part of an 8.9 ms scalar block. It cannot independently displace the 74.8 ms coordination callback. A larger native port would have to amortize policy duplication, catalog lifetime management, weather updates and parity tests across other callers. This experiment establishes no full-turn payoff for that investment. [Integrated probe](benchmarks/observer-supply-scheduling/final-supply-boundary-batch.json).

**Resource and lifetime checks.** The probe ABI is private to the paired Python and JavaScript at `376f606fb8c6f09e91a7a3a5fcb0adf7cca96576`. The decision header uses six signed 64-bit words per donor plus mode/route handles. Pricing uses a twelve-word signed 32-bit header followed by daily weights and hazard ratios, and returns five signed 32-bit words per row. Installing the probe loads both ends together. There is no saved or network protocol. Each packet belongs to one synchronous options call and is discarded before the next authoritative order. It permits at most 256 source rows, 1,024 unique routes, 16,384 wide input words, 1,024 price rows and 131,072 price input words. Exceeding a probe limit fails the experiment. No game order is retried. Market receipts, funds, troops, personnel, reservations, command books, access and physical slots are still checked by the live planner and command. No balances are written by the component and no additional state enters a save.

In the one-turn experimental sizing run, Python GC-tracked objects rose from 383,188 to 424,309 including diagnostic receipts. Zero Decision or Packet objects remained at the end. Main V8 used heap went from 67.1 to 90.4 MiB, worker V8 from 11.5 to 13.9 MiB, Pyodide linear capacity stayed at 195.1 MiB, and aggregate Chromium RSS went from 1,963.3 to 1,983.6 MiB. RSS may count shared pages more than once. These measurements cover this diagnostic and do not establish long-term retention or leakage. The 100-turn sequence was not repeated for the excluded runtime. Existing touch browser coverage runs in desktop-host Chromium emulation.

**Correctness caught a real ordering difference.** The initial batching attempt matched July's save while reversing the insertion order of `source_rations` and `too_late_or_already_covered` for a lane into Chaisang. Nineteen of 400 audited regional/selection events reflected the difference. Recording rejection slots at their original position and applying their outcomes in order removed it. On the four original saves the corrected prototype matched the control's full ordered regional quotes, rejection counters, selected alternatives and end saves. The first turns considered 0, 72, 833 and **1,910** offers respectively. Separate one-turn browser checks on the same four inputs matched the complete reconstructed views, AI and logistics digests, RNG states and draw counts. The July save reached 59,116 draws in both builds. Fault injection and a worker restart confirmed one command per turn and authoritative reads during recovery. [View and RNG receipts](benchmarks/observer-supply-scheduling/four-view-receipts.jsonl) · [Worker recovery](benchmarks/observer-supply-scheduling/prototype-worker-recovery.json). The prototype never reached the retention gate, so the four single-turn comparisons are its behavioral evidence. There is no new 20-turn or 900-turn parity claim. [First differing receipt](benchmarks/observer-supply-scheduling/pre-fix/first-mismatch.json).

## CI calibration

Campaign runs already had separate Python and Rust duration tables, deterministic longest-first placement, six jobs per backend and a ten-job campaign concurrency cap. We fitted per-module medians on three earlier passing full runs, 48493804767, 48520814112 and 48525603424. The first was scheduled on main and supplies a sensitivity observation. The other two were on the development branch. Run 48539060759 evaluated the fits and informed the device-specific choice before running the revised schedule on GitHub.

The held-out Python total was 2,557 seconds against a 3,207-second estimate. Rust totaled 3,700 seconds against 3,856 estimated. Five newer modules had no old estimate. They received a combined 300 seconds of fallback weight per backend despite taking 30.2 seconds on Python and 32.8 seconds on Rust in the fitted tables. Every one still ran. On the held-out run the mean absolute module prediction error dropped from 4.64 to 2.03 seconds on Python and from 5.39 to 1.98 seconds on Rust. The aggregate concealed the problem in Rust shard 2. It measured 938.7 seconds in modules and 948 seconds in its test step against 771.3 seconds predicted. Portraits accounted for 343.8 seconds (252.0 estimated), hazard marches 92.3 (66.0), and city development 83.5 (59.1). Across sufficiently long modules the shard ran at about 1.22 times the three-run module medians. Rust shard 1 was about 0.78 times its medians. Both stale module estimates and differences shared by modules on a runner matter.

The two longest portrait case-completion intervals were approximately 160 and 146 seconds, including surrounding fixture time. Both are in `PortraitReleaseTests`, whose class fixture builds the portrait index. Splitting those methods would repeat the fixture or change its sharing. The whole module still fits within a single early shard. The scheduler therefore keeps module boundaries, setup/teardown and all test cases intact.

**Retained adjustment.** The full campaign weights changed from **2:2:2:2:1:1** to **5:5:5:5:3:2**, equivalent to 20/20/20/20/12/8 percent. Two percentage points move from the usually late sixth shard to the fifth. Matrix ordering, concurrency limits, timeouts, cancellation behavior and gate dependencies are the same. Missing duration entries retain the 60-second scheduling fallback and must still appear exactly once. On the reviewed control Python 6 waited 530 seconds after its prerequisites, while Rust 2 determined gate readiness. Equal weights would have predicted a 1,267-second final campaign completion in that run. The moderate split with refitted estimates predicted 1,027 seconds against the observed 1,114, holding start times and non-module costs fixed. Adjusting moved modules by the relative speed of source and destination runners narrows the predicted gain to 26 seconds (1,088 versus 1,114). These are counterfactual completion offsets from workflow start. Browser or soak jobs can become critical first.

Touch case-duration estimates also use the three-run median. On the validation run mean absolute per-case prediction error improved from 15.75 to 6.16 seconds. Simulated largest assigned case-time sum decreased from 1,205 to 1,148 seconds. Desktop error rose from 6.23 to 9.55 seconds on a refit, so desktop keeps its prior estimates. Each device still runs all 59 selected cases across three shards. Summed case times include work on two browser workers and can exceed shard wall time. [Campaign model and observations](benchmarks/observer-supply-scheduling/model.json) · [Browser comparison](benchmarks/observer-supply-scheduling/browser-model.json).

## Full workflow results

The first scheduler commit was `c03ada8468a9dd2a0f0381bb7f4213e4eb8c8aec`. The full verification on the technical commit used `376f606fb8c6f09e91a7a3a5fcb0adf7cca96576`. A later documentation-only commit publishes its terminal timing receipts.

| Full run | Wall s | Successful jobs, sum s | Named tests, sum s | Mixed build/test, sum s | Longest wait after prerequisites | Final prerequisite | Longest campaign test step |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| [48525603424](benchmarks/observer-supply-scheduling/ci-48525603424.json) | 1,051 | 13,627 | 11,969 | 412 | 557 s, campaign-rules (python, 6) | browser-ui (touch-chromium, 1), 696 s tests | 798 s, campaign-rules (rust, 3) |
| [48539060759](benchmarks/observer-supply-scheduling/ci-48539060759.json) | 1,163 | 13,147 | 11,443 | 412 | 530 s, campaign-rules (python, 6) | campaign-rules (rust, 2), 948 s tests | 948 s, campaign-rules (rust, 2) |
| [48544953963](benchmarks/observer-supply-scheduling/ci-48544953963.json) | 1,191 | 13,514 | 11,874 | 424 | 437 s, campaign-rules (python, 6) | campaign-rules (rust, 4), 831 s tests | 876 s, campaign-rules (rust, 1) |
| [48548481951](benchmarks/observer-supply-scheduling/ci-48548481951.json) | 1,031 | 13,328 | 11,642 | 395 | 463 s, campaign-rules (python, 6) | campaign-rules (python, 2), 674 s tests | 692 s, campaign-rules (rust, 4) |

The reviewed run took 19m 23s. The revised schedule took **19m 51s** and **17m 11s** in two full runs. Module estimates were more accurate in both: Python mean absolute module error moved from 5.03 to 2.64 seconds and 5.41 to 3.12 seconds on the two runs respectively; Rust moved from 5.81 to 2.80 and 4.74 to 3.05 seconds. The first run moved portraits to Rust 1, where it still took about 340 seconds. Its final prerequisite was Rust 4, whose start lagged its dependencies by 175 seconds. On the repeat Python 2 determined completion, even though Rust 4 had the longest test step. Queueing and per-runner variation changed the critical path. These observations support retaining the recalibration and do not establish a repeatable wall-time reduction. [Exact technical run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48548481951) · [Final per-job timing breakdown](benchmarks/observer-supply-scheduling/ci-48548481951.json).

Wall time runs from workflow start to terminal update. Summed successful-job elapsed and named test-step elapsed are parallel job-seconds. The mixed category includes steps combining setup or builds with checks. The JSON for each run lists every job, its start offset, delay after the last executed prerequisite and each step at GitHub’s one-second precision. Runner capacity, matrix concurrency and other jobs can all contribute to delayed starts.

Both recalibrated runs had **34 successful jobs and three conditionally skipped jobs**. Per-module receipts accounted for all 193 modules once per backend. The verbose unittest logs independently reported all 2,173 case identities once per backend, matching the reviewed control. Python included five intentional skips and Rust included zero. Each device recorded the same 59 case IDs and titles. The complete soak matrix, parity checks and required gate dependencies also matched. [Cross-run coverage](benchmarks/observer-supply-scheduling/coverage.json).

## Reproduce

The [evidence directory](benchmarks/observer-supply-scheduling/) contains the original per-module timing rows, browser case timings with attempts, assignment lists, and workflow/job/step costs for each run in compressed JSON. The final technical run's job-level file is also published as ordinary JSON for direct viewing on GitHub. Each execution receipt lists actual verbose unittest case IDs per job. The two runners' manifests have the same case multiplicities on each backend.

From the repository root, use the reviewed commit for original estimates and the technical commit for the recalibration and diagnostic tools. The three training receipts must precede any evaluation receipts.

```sh
out=docs/benchmarks/observer-supply-scheduling
old=ca284472108708311d43eb6d80fb2b2bb9bcdfa4
set -- "$out/run-48493804767.json.gz" "$out/run-48520814112.json.gz" "$out/run-48525603424.json.gz"
python3 -B tools/ci/calibrate_campaign_shards.py fit "$@" > /tmp/observed-campaign-durations.json
cmp /tmp/observed-campaign-durations.json tools/ci/campaign-durations.json
node tools/browser-tests/audit-shard-estimates.cjs fit-touch "$old" "$@" > /tmp/observed-browser-durations.json
cmp /tmp/observed-browser-durations.json tools/browser-tests/case-durations.json
python3 -B tools/ci/calibrate_campaign_shards.py assess "$@" "$out/run-48539060759.json.gz"
node tools/browser-tests/audit-shard-estimates.cjs assess "$old" "$@" "$out/run-48539060759.json.gz"
PYTHONPATH=tests python3 -B -m unittest test_remake_ci_shards
node tools/browser-tests/verify-shards.mjs desktop-chromium
node tools/browser-tests/verify-shards.mjs touch-chromium
```

To verify a full run from GitHub while its short-lived artifacts are available, set `RUN_ID` and `SHA` to the run ID and exact head commit. Use a fresh directory for downloads. The collector checks the observed module sets against the registry and backend. The case check compares the complete multiset of executed case identities against the reviewed control.

```sh
repo=kai987/Three-Kingdoms2-King-mainland
dir=build/verify-schedule/$RUN_ID
mkdir -p "$dir"
gh api "repos/$repo/actions/runs/$RUN_ID" > "$dir/run.json"
gh api --paginate --slurp "repos/$repo/actions/runs/$RUN_ID/jobs?per_page=100" > "$dir/jobs.json"
gh run download "$RUN_ID" -p 'campaign-timings-*' -p 'browser-timing-summary-*' -D "$dir"
git show "$SHA:.github/workflows/web-checks.yml" > "$dir/workflow.yml"
python3 tools/ci/observer-workflow-time.py "$dir/run.json" "$dir/jobs.json" "$dir/workflow.yml" "$SHA"
python3 -B tools/ci/calibrate_campaign_shards.py collect "$dir" "$dir/timings.json.gz"
python3 -B tools/ci/observer_case_receipts.py "$dir" "$dir/executed.json.gz" --compare "$out/executed-48539060759.json.gz"
```

For the runtime comparison use two independent exports of the same game on loopback. Install the experiment into the second export only. Use the existing 227-02 / 850501 July checkpoint with SHA-256 `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`. The export patcher removes diagnostic timer statements from the experimental packet classes and installs the normal planner on all unsupported entry paths. Do not install a diagnostic mode in an uninstrumented screening session.

```sh
python3 -B game/build_web.py --out build/screen/control
python3 -B game/build_web.py --out build/screen/experiment
python3 -B tools/browser-tests/export-supply-screen.py build/screen/experiment
node tools/browser-tests/attribute-saved-turn.mjs CONTROL_URL JULY_SAVE supply-boundary
node tools/browser-tests/attribute-saved-turn.mjs CONTROL_URL JULY_SAVE supply-boundary-batch
node tools/browser-tests/attribute-saved-turn.mjs CONTROL_URL JULY_SAVE supply-boundary-batch-size
node tools/browser-tests/attribute-saved-turn.mjs CONTROL_URL JULY_SAVE supply-boundary-audit
node tools/browser-tests/attribute-saved-turn.mjs CONTROL_URL JULY_SAVE supply-boundary-batch-audit
node tools/browser-tests/measure-saved-turn.mjs LOCAL_BUILD_URL JULY_SAVE 3
```

Use the last command in each of the eight sessions in the [declared order](benchmarks/observer-supply-scheduling/screen-plan.txt). Repeat the two audit commands on the other three checkpoints. To reproduce the four isolated view/RNG receipts, apply the [diagnostic patch](benchmarks/observer-supply-scheduling/four-view-probe.patch.gz) to the existing compare-supply-windows harness in a disposable checkout and pass the two loopback URLs and four saves. The raw screening JSON has the input hash, output checksum and each complete command duration. The initial unsuccessful experiment and its samples are retained separately in the [pre-fix directory](benchmarks/observer-supply-scheduling/pre-fix/).
