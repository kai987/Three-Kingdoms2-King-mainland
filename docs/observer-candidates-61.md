# Stage 6.1 · Supply candidate generation

**Retain H on the development branch.** July 736 improved across all six initial pairs. A separate eight-pair confirmation reduced the median full browser turn from 1,303.40 to **1,255.10 ms** (48.30 ms faster, 3.71%). It won six of eight pairs and reduced P95 from 1,386.10 to 1,319.90 ms. The one-second goal remains **255.10 ms** away on this confirmation. The full five-turn July sequence saved 202.25 ms at the median.

The improvement is concentrated in July. Restoring turns 1, 181 and 721 took an extra 8.35, 3.05 and 7.85 ms respectively at the median. In consecutive play, turns starting at 1 and 721 improved while the sequence starting at 181 cost an extra 8.30 ms per turn at the median. All passed the predeclared tolerance of the larger of 25 ms and 3%. Peak browser process memory rose 5.74% during the separate 100-turn run. Pyodide capacity held steady.

All 56 required pairs qualified under load controls. Of 596 complete commands, 480 qualified and 116 belonged to the 13 rejected pairs. The full log preserves each attempt. No scored sessions ran during the local correctness checks or instrumented profiles. The host took about 80 minutes to settle after the memory test. Load varied during the separate profiling runs, so those timings serve only to identify remaining work.

The [retained build](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/77ab8cd7a4cece3ae3f58be88f280ab38a953919) matched H across 5,137 export files except for two build identity records. Both the Python archive and WASM module match the versions timed.

## What changed

The [protocol](benchmarks/observer-candidates-61/protocol.md) was recorded before the candidate. The control [E](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/061fab04734cf963312538fd4a45d87087a87648) runs the accepted Stage 5.8 code. [H](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/00cd85fe5ae335e8676be266b4a9700d30412090) includes the physical route reuse from [G](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/b31355ec957a6e02709102df31e1d77434c443b1). The full browser comparison measures that combined change. An independent, untimed replay of G isolates the extra generation work saved in Stage 6.1. Stage 6.0's original selection stands.

* Classify a potential donor only when a fresh page asks for it. Reuse its eligible row or exclusion within that plan, preserving budget order. A new plan clears these entries, including after orders that change shared personnel, departure capacity, commitments, stock or money.
* Reuse the remaining quantity of the same immutable demand at the same delivery boundary. Replace the lookup when the request or plan changes. Keep payment for eligible gold-only transfers. Check weather and the ability to pay for the return first.
* For calm regional trips, check the dated safety requirement and the open demand before pricing the escort's ordinary travel and wait. Retain both ice checks in adverse weather. With zero starting credit the batch can price the combined weight with one ceiling. The existing scalar calculation independently checks each actual price.
* Share physical route facts only within a valid phase. The calendar, weather, active roads, ownership, transit permissions, mode policy and grain scale remain dependencies. Preserve departure offsets for the return and fall back to full seasonal estimates when necessary.

July 736 still evaluated 1,910 offers. Ordinary eligibility now covered exactly 1,075 distinct requested plan and city pairs across 40 partial calls, compared with 1,545 rows across 27 full calls. Dated demand calculations fell from 2,679 to 384. Regional meal calculations fell from 1,492 to 230. Of the 156 ordinary quotes that would yield no grain or gold, 11 could be omitted before construction and 145 still reached the normal later checks.

Across 20 commands, 403 partial donor calls replaced 296 full calls, reducing city checks by 3,724. The extra calls and page indexes also have a cost. Batching covers 735 fresh groups in H and 274 in E, so the batch itself handles more trips. Only the complete command comparison can establish the net effect.

## Correctness

The [paired comparison](benchmarks/observer-candidates-61/parity.json) includes five consecutive browser commands from each pinned input. Both builds match the archived control on 2,100 ordered AI entries, RNG state and draw count, save and browser-view checksums, 6,946 offers on 669 pages and 2,357 fresh offers across 735 groups. Independent native replays match the ordered rejection evidence, including 145,364 rejections, across all three versions. The economic planner produced the same 1,345 plans for 45,272 city rows. Both [desktop](benchmarks/observer-candidates-61/raw/recovery-desktop-H.json) and [touch](benchmarks/observer-candidates-61/raw/recovery-touch-H.json) recovery matched.

The [scalar cross-check](benchmarks/observer-candidates-61/differential.json) covered 10,388 trips, 7,416 regional meal calculations, 6,155 physical profiles and 3,167 shipment calculations. The new tests exercise overlapping donor pages, changes to stock and personnel, revised installments and inclusive deadlines, paid gold-only transfers, calm price rejection and ice precedence.

The [720-turn continuation and 180-turn opening](benchmarks/observer-candidates-61/campaigns.json) match byte for byte, including 27 reloads. Each local backend ran 384 tests. Python had five skips and Rust had none. The 47 evidence tests, Rust unit and integration suites, WASM build check and 24,689 parity vectors passed. See the [local results](benchmarks/observer-candidates-61/local-H.txt).

## Measurement

Both builds used the same M1 Pro, four private save hashes, Chromium 156.0.8078.4, allocator, Pyodide 314.0.7 and WASM. Each timed command includes simulation, conversion and UI completion. Browser startup, initial save load and subsequent checks are outside the interval. Profiling and work counting ran separately. Each pair alternated the order of builds according to the published schedule. Each session required a two-second preflight with at least 40% CPU idle and one-minute load at most 10. The session had to retain at least 25% idle and peak at no more than 12 load. Eligible pairs also had to be within eight idle percentage points and three load units. Only the first qualifying attempt for each block contributes to the selection. Every timed sample, including exclusions, must match its expected checksum.

## Complete browser turns

596 timed commands across 138 completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands from that checkpoint.

### Screen

48 of 48 pairs qualified, covering 432 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | E median | H median | Change | First E | First H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Restore 1 | 24 | 739.75 | 748.10 | +1.13% | 746.40 | 748.10 |
| Restore 181 | 24 | 842.80 | 845.85 | +0.36% | 842.80 | 846.35 |
| Restore 721 | 24 | 1,163.55 | 1,171.40 | +0.67% | 1,163.55 | 1,171.40 |
| Restore 736 | 24 | 1,255.35 | 1,215.75 | -3.15% | 1,255.35 | 1,229.85 |
| Window 1 | 30 | 658.90 | 644.25 | -2.22% | 663.40 | 647.60 |
| Window 181 | 30 | 893.80 | 902.10 | +0.93% | 892.20 | 903.35 |
| Window 721 | 30 | 1,287.85 | 1,257.80 | -2.33% | 1,277.40 | 1,274.75 |
| Window 736 | 30 | 1,192.90 | 1,143.25 | -4.16% | 1,192.90 | 1,143.25 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs E |
| --- | ---: | ---: | ---: | ---: | ---: |
| E | 1,255.35 | 1,260.71 | 1,339.10 | 1,353.20 | — |
| H | 1,215.75 | 1,216.44 | 1,262.90 | 1,284.50 | 6/6 |

| July sequence | E median | H median | Change |
| --- | ---: | ---: | ---: |
| 736 | 1,310.85 | 1,281.60 | -2.23% |
| 737 | 1,159.80 | 1,138.40 | -1.85% |
| 738 | 1,137.05 | 1,085.40 | -4.54% |
| 739 | 1,353.75 | 1,303.65 | -3.70% |
| 740 | 1,117.10 | 1,068.35 | -4.36% |
| Five-turn total | 6,080.65 | 5,878.40 | -3.33% |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E | 48 | 64.98 | 46.35 | 71.16 | 5.48 | 11.06 |
| H | 48 | 57.66 | 50.11 | 70.72 | 5.36 | 9.83 |

### Fresh July confirmation

8 of 8 pairs qualified, covering 48 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | E median | H median | Change | First E | First H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Confirm 736 | 24 | 1,303.40 | 1,255.10 | -3.71% | 1,305.60 | 1,248.50 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs E |
| --- | ---: | ---: | ---: | ---: | ---: |
| E | 1,303.40 | 1,304.95 | 1,386.10 | 1,414.00 | — |
| H | 1,255.10 | 1,243.74 | 1,319.90 | 1,348.80 | 6/8 |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E | 8 | 63.57 | 55.03 | 60.07 | 8.12 | 9.85 |
| H | 8 | 63.38 | 50.53 | 59.74 | 8.39 | 8.94 |

## Separate diagnostics

G is the archived Stage 6.0 implementation. The difference between G and H isolates the extra work avoided during generation. Ordinary attempts count routes submitted for detailed pricing. Empty ordinary quotes have neither net grain nor gold. A smaller number of city rows can require more calls to price partial donor groups. Each call visits only the requested subset for classification.

| Operation | July E | July G | July H | 20 turns E | 20 turns G | 20 turns H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `groups` | 83 | 83 | 83 | 735 | 735 | 735 |
| `source_visits` | 1600 | 1600 | 1600 | 16802 | 16802 | 16802 |
| `pairs` | 4621 | 4621 | 4621 | 49158 | 49158 | 49158 |
| `donor_passes` | 27 | 27 | 40 | 296 | 296 | 403 |
| `donor_checks` | 1545 | 1545 | 1075 | 15432 | 15432 | 11708 |
| `crew_selection` | 2225 | 2225 | 2077 | 24948 | 24948 | 23557 |
| `after` | 2679 | 2679 | 384 | 16716 | 16716 | 3486 |
| `meal` | 1492 | 1492 | 230 | 12778 | 12778 | 7416 |
| `ordinary` | 272 | 272 | 272 | 1578 | 1578 | 1578 |
| `ordinary_constructed` | 272 | 272 | 261 | 1574 | 1574 | 1230 |
| `ordinary_empty` | 156 | 156 | 145 | 891 | 891 | 547 |
| `market_candidate` | 412 | 412 | 412 | 1983 | 1983 | 1983 |
| `granary_candidate` | 309 | 309 | 309 | 1866 | 1866 | 1866 |
| `lane_records` | 4611 | 4611 | 4611 | 49054 | 49054 | 49054 |
| `rejections` | 13609 | 13609 | 13609 | 145364 | 145364 | 145364 |

Counts from separate supply replays. The turn rows include all callers. Other rows count work inside fresh offer groups. No counters ran in the latency sessions.

| Work | July E | July H | 20 turns E | 20 turns H |
| --- | ---: | ---: | ---: | ---: |
| `wide_calls` | 25 | 25 | 274 | 274 |
| `small_calls` | 58 | 58 | 461 | 461 |
| `batches` | 25 | 83 | 274 | 735 |
| `projection` | 359 | 151 | 8260 | 7883 |
| `small_projection` | 222 | 14 | 606 | 229 |
| `certificate_prices` | 1135 | 919 | 4924 | 3791 |
| `safe_options` | 1344 | 1296 | 11428 | 11162 |
| `physical` | 378 | 225 | 2582 | 1565 |
| `loss_profiles` | 573 | 209 | 2248 | 1440 |
| `meal` | 1492 | 230 | 12778 | 7416 |
| `ration_budget` | 1492 | 0 | 12778 | 0 |
| `turn_receipt_scan` | 110 | 27 | 1031 | 296 |
| `turn_conflicts` | 117 | 2 | 559 | 4 |
| `reason_maps` | 4611 | 4611 | 49054 | 49054 |
| `granary_sources` | 1175 | 1175 | 13222 | 13222 |
| `market_sources` | 1172 | 1172 | 13340 | 13340 |
| `offers_local` | 10 | 10 | 101 | 101 |
| `offers_ordinary` | 90 | 90 | 587 | 587 |
| `offers_granary` | 251 | 251 | 1202 | 1202 |
| `offers_regional` | 89 | 89 | 467 | 467 |

The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.

| Worker measurement in ms | E | H |
| --- | ---: | ---: |
| AI queue | 25.90 | 26.10 |
| arrivals | 115.60 | 105.70 |
| convoy movement | 16.00 | 15.00 |
| diplomacy | 13.40 | 13.20 |
| domestic orders | 65.50 | 64.50 |
| economic planning | 167.40 | 166.50 |
| faction settlement | 65.30 | 62.00 |
| military provisioning | 71.70 | 72.80 |
| offensive planning | 19.70 | 17.90 |
| other Python | 34.50 | 35.60 |
| other strategic AI | 162.30 | 162.80 |
| reinforcement | 15.30 | 14.90 |
| response encoding | 54.20 | 55.30 |
| transaction snapshot | 30.10 | 27.40 |
| transport scheduling | 642.70 | 539.80 |
| validation | 112.80 | 114.10 |
| view construction | 112.30 | 113.40 |
| view packing | 3.70 | 3.90 |
| enumeration_ms | 475.50 | 390.10 |
| abi_total_ms | 48.20 | 45.80 |
| copy_ms | 9.90 | 10.00 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| E | 1,705.97 | 281.06 | 281.06 | Pass |
| H | 1,803.81 | 281.06 | 281.06 | Pass |

## Verification and delivery

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Supply candidate | [00cd85fe](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/00cd85fe5ae335e8676be266b4a9700d30412090) | [Run 49465815996](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49465815996) | 34 | 3 |
| Retained runtime | [77ab8cd7](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/77ab8cd7a4cece3ae3f58be88f280ab38a953919) | [Run 49483145156](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49483145156) | 34 | 3 |

[Reproduction](benchmarks/observer-candidates-61/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-candidates-61/revisions.json) · [Build hashes](benchmarks/observer-candidates-61/exports.json) · [Retained export](benchmarks/observer-candidates-61/retained.json) · [Results and gates](benchmarks/observer-candidates-61/results.json) · [All sessions](benchmarks/observer-candidates-61/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-candidates-61/SHA256SUMS)
