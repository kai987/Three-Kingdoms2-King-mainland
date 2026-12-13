# Stage 5.2 · Repeated strategic AI decisions

**Keep the improvement on the development branch.** The fresh July confirmation cut the full-turn median by 6.13%, from 1,410.65 to 1,324.20 ms. All eight pairs improved. The opening median increased by 1.64%. The one-second goal remains open.

[Precommitted protocol](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/14c938e0a9c21375a46ee29f9e38a59c6df4a169/docs/benchmarks/observer-decision-cycle/protocol.md) · [Candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/2f934b06f52afbf52c6ac23a6ea5d6d8f948750c) · [Measurements](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/7f4656757975f118e1ec9daadc83aa4774887dc7/docs/benchmarks/observer-decision-cycle) · [Reproduce](benchmarks/observer-decision-cycle/REPRODUCE.md)

## Complete Chromium commands

A is the accepted engine. B is the Stage 5.2 candidate. Timings are milliseconds from issuing the observer command to the completed UI update, including worker messaging and data conversion. Restoring the input and digesting the output happen outside the timer. Each of the first four rows uses 12 restores per build, three in each of four fresh browser sessions. The July confirmation is independent and uses 24 more per build. The P95 is the nearest rank, which equals the maximum for a sample of 12. Negative changes indicate faster commands.

| Turn | Median A | Median B | Change | Mean A → B | P95 A → B | B wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [1](benchmarks/observer-decision-cycle/raw/1/screen.json) | 766.20 | 778.80 | +1.64% | 783.62 → 789.47 | 883.20 → 936.60 | 3/4 |
| [181](benchmarks/observer-decision-cycle/raw/181/screen.json) | 876.50 | 865.75 | -1.23% | 874.77 → 865.92 | 947.50 → 941.20 | 2/4 |
| [721](benchmarks/observer-decision-cycle/raw/721/screen.json) | 1,270.30 | 1,195.00 | -5.93% | 1,296.93 → 1,231.68 | 1,467.00 → 1,420.50 | 4/4 |
| [736](benchmarks/observer-decision-cycle/raw/736/screen.json) | 1,379.10 | 1,274.75 | -7.57% | 1,388.60 → 1,283.09 | 1,524.40 → 1,423.20 | 4/4 |
| [736 confirmation](benchmarks/observer-decision-cycle/raw/736/confirm.json) | 1,410.65 | 1,324.20 | -6.13% | 1,418.48 → 1,317.86 | 1,519.20 → 1,447.10 | 8/8 |

July cleared the 1,350 ms ceiling, median, mean, P95 and pair requirements in both rounds. The independent maximum fell from 1,603.60 to 1,483.60 ms. The confirmed median saved 86.45 ms. Another 324.20 ms (24.5% of B) would bring it to one second. None of the 36 July restores per build reached that target.

**Opening cost.** The first turn's pooled median rose 12.60 ms and its P95 rose 53.40 ms even though three session medians fell. This checkpoint had no repeated demand comparisons. The early samples show no reliable speedup. The rule for other checkpoints limits median increases to the larger of 25 ms and 3%. It does not bound their tails.

## Consecutive turns

Two fresh blocks of five commands per build per checkpoint used reversed build order. Pooled medians and the median of paired differences are different statistics. The savings column pairs the same block and turn before subtracting B from A.

| Start | A median | B median | Change | Paired saving | B faster |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 659.95 | 661.50 | +0.23% | +10.55 | 8/10 |
| 181 | 940.95 | 952.80 | +1.26% | -7.85 | 4/10 |
| 721 | 1,350.35 | 1,250.40 | -7.40% | +76.95 | 10/10 |
| 736 | 1,310.65 | 1,210.15 | -7.67% | +78.10 | 10/10 |

All 20 matched late-game commands ran faster. The two early windows had small increases in their pooled medians. All four stayed inside the preset allowance. The measurements describe this machine and these replays. Browser startup is separate. The four receipt sessions per build had median readiness times of 2,567.99 ms for A and 2,672.26 ms for B.

[80 timed window commands](benchmarks/observer-decision-cycle/raw/windows.jsonl) · [Host load](benchmarks/observer-decision-cycle/raw/host.jsonl) · [All 144 restores](benchmarks/observer-decision-cycle/raw)

## Where the time went

In the first July worker profile, transport scheduling used 515.5 ms, economic planning used 175.5 ms, and other strategic AI used 351.8 ms. The candidate used 466.9, 158.8 and 338.4 ms in the corresponding phases. A separate pass attributed 467.9 → 423.3 ms to evaluating supply candidates and 71.1 → 54.4 ms to military provisioning. The first pass measures exclusive phases and the second looks inside those phases. They overlap. Each pass is a single instrumented observation. Only the uninstrumented complete commands above determine performance.

| Start | Transport ms | Economy ms | Other strategic AI ms | Staging checks / distinct paths in A | Demand comparisons in A |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10.2 → 11.0 | 119.5 → 119.4 | 231.1 → 240.7 | 73 / 15 | 0 |
| 181 | 210.6 → 200.4 | 140.0 → 122.9 | 287.3 → 278.1 | 18 / 5 | 953 |
| 721 | 576.2 → 522.9 | 183.8 → 159.9 | 352.0 → 336.3 | 94 / 39 | 11,425 |
| 736 | 515.5 → 466.9 | 175.5 → 158.8 | 351.8 → 338.4 | 252 / 95 | 17,774 |

The opening has little transport work. A change that saves time on repeated supply offers can have little effect there. Even after the change, candidate evaluation accounts for over 400 ms in this July profile.

## Repeated work

[Independent worker counters](benchmarks/observer-decision-cycle/work.py) ran only inside the strategic AI phase. The totals cover four five-command sequences.

| Computation | July A → B | All 20 turns A → B |
| --- | ---: | ---: |
| Directed leg lookups | 19,814 → 7,063 | 367,436 → 232,773 |
| Army segment budgets | 1,656 → 878 | 17,950 → 10,291 |
| Seasonal production multipliers for planning | 5,757 → 1,608 | 118,857 → 31,719 |
| Demand key evaluations | 28,324 → 990 | 219,022 → 9,728 |
| Full demand comparisons | 17,774 → 2,480 | 128,010 → 14,403 |
| Alliance checks | 3,670 → 2,916 | 50,944 → 41,525 |
| Weather movement evaluations | 2,251 → 1,487 | 35,491 → 26,821 |
| Forecast table lookups | 12,010 → 13,398 | 137,892 → 151,638 |
| Staging checks | 252 → 252 | 2,476 → 2,476 |
| Supply trip calls | 1,442 → 1,442 | 10,388 → 10,388 |
| Command book checks | 2,962 → 2,962 | 66,904 → 66,904 |

Reusing weather inputs introduced 13,746 extra forecast table lookups across the 20 turns. Lookups can hit an existing forecast. Likewise the cargo loop still calculates each daily loss, quotient and remainder. Calling a helper less often can merely move arithmetic into the loop. The study counts neither change as eliminated decisions.

### Reuse and invalidation

- Reinforcement and rally choices share an itinerary for the same owner and route object in one read-only comparison. Each troop combination recomputes its load, credit, holdings and funding. The comparison closes on exit, including exceptions, before a march or delivery can consume resources. The defensive scan groups incoming marches and checks each opposing alliance once per scan.
- Each economic forecast batch shares regional seasonal values for its dates. It rebuilds the schedule on the next batch. Current receipts and commitment details stay separate. Copies of mutable batch balances isolate later work.
- Supply lanes retain the same ordering and eligibility checks. An immutable demand computes its key once. Once the comparison has established equality, adjacent references to the identical demand can skip structural comparison. The code accumulates each blocking reason and keeps the same offer order.
- Cargo leg decomposition lasts one page. Within a quotation, projections share the same directed sections, weather observations and section endpoints. Date, offsets and conservative mode still enter the final price. Temporary inputs expire when the read ends. Snow, ice or public observation changes invalidate the underlying physical forecast even on the same turn.

This revisits parts of [Stage 4.8](observer-fresh-quotes.md) with shorter-lived projection inputs and new reinforcement reuse. [Stage 4.9](observer-memory-isolation.md) showed that process order also affected browser RSS. No attribution of memory changes to a single cache is possible here. Both builds use the same Rust module, WASM, worker, UI and Pyodide runtime. No new cross-language boundary is involved.

## Correctness

Both fresh builds reproduced the [Stage 5.1 control](benchmarks/observer-dated-routing/raw) for the four pinned inputs. The worker replay checks ordered decisions, action digests and supply pages. Separate browser commands compare the complete logical view, RNG state and draw count and save checksum at every step. Two sets of disposable profile workers also reached those same saves and RNG states.

| Five commands from | AI actions | Supply pages | Offers | Exact steps |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 510 | 29 | 15 | 5/5 |
| 181 | 533 | 112 | 383 | 5/5 |
| 721 | 534 | 257 | 2,564 | 5/5 |
| 736 | 523 | 271 | 3,984 | 5/5 |
| **Total** | **2,100** | **669** | **6,946** | **20/20** |

The first July command retained 107 action entries, 70 pages and 1,910 offers. Both runs ended that command with RNG state 344408182 and draw count 59116. [Control](benchmarks/observer-decision-cycle/raw/736-A.json) and [candidate](benchmarks/observer-decision-cycle/raw/736-B.json) include the full save and view digests. Checkpoint windows come from related campaign states, so the 20 steps do not represent 20 independent campaigns.

- The [720-turn continuation and 180-turn cold opening](benchmarks/observer-decision-cycle/campaigns.json) used the native Rust backend in separate processes. Both arms produced byte-identical records, also matching the published reference streams through 21 and six reloads respectively. Only the browser tests check browser views.
- Desktop and touch emulation each covered normal results, a missing employee, a stale catalog and an unknown response version. Each advanced exactly one turn. Fault cases recovered with a single full read. A compact restart reproduced the second turn's checksum.
- [Local checks](benchmarks/observer-decision-cycle/local-checks.txt) passed Rust formatting, crate tests, WASM build verification, 47 evidence checks and 24,689 reference vectors. The focused suite ran 218 tests per backend, with four skips on Python and none on Rust. The seven new tests cover partial funding, exceptions, weather changes, repeated and fresh demand entries, cargo remainders, per-page lifetimes and mutable forecast buffers.
- [Full verification](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49067232235) on [2f934b06](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/2f934b06f52afbf52c6ac23a6ea5d6d8f948750c) passed 34 jobs on attempt one. The workflow skipped three conditional jobs for offline evidence, documentation and scoped testing. The [job list](benchmarks/observer-decision-cycle/candidate-ci.json) records each status.

## Memory and save round trips

Each build completed 100 turns from July, three compact reloads, a switch to a different scenario and a return to the original save. Both produced the same turn 836 checksum after restoring. Each used one fresh desktop Chromium process group. A ran first. RSS is sampled, includes shared pages and can vary with launch order.

| MiB | A | B | Change |
| --- | ---: | ---: | ---: |
| Ready RSS | 1,788.23 | 1,801.50 | +0.74% |
| Peak RSS during commands | 2,167.88 | 2,108.67 | -2.73% |
| Peak including reloads and switch | 2,347.88 | 2,108.67 | -10.19% |
| Pyodide high water | 281.00 | 281.06 | +0.02% |

The [memory checks](benchmarks/observer-decision-cycle/memory.json) used 991 RSS samples for A and 951 for B. The limits were 110% of A for peak command RSS and 120% for Pyodide capacity. No speed measurement used these instrumented sessions.

## Delivery

The [control](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/6495c0b57fb66f5a1f42f95e3296dc7582b07336) matches [main at the start of this stage](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/dcaa3c478194c74036a784d6a7f0b74b0eb1a816) outside documentation. Rebuilding from the pinned Git revisions reproduced both 5,137-file exports. Only the engine metadata, build index and Python archive changed. [Build identities](benchmarks/observer-decision-cycle/builds.json) list all ten changed runtime modules. The [file manifest](benchmarks/observer-decision-cycle/SHA256SUMS) covers the evidence, scripts and reports in the benchmark directory. The original saves remain private.

The development branch retains [the verified code](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/2f934b06f52afbf52c6ac23a6ea5d6d8f948750c). Subsequent commits contain documentation and evidence only. Main and the public game remain unchanged.
