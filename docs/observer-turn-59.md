# Stage 5.9 · Whole spectator turns

**Keep Stage 5.8 on the development branch.** July turn 736 missed the 1,000 ms goal. The candidate went from a control median of **1,297.35 ms to 1,225.80 ms** across 24 Chromium restores per build. It won all six qualified July pairs, reduced the median by 71.55 ms and left 225.80 ms to the one-second mark. Its maximum was worse, 2,676.10 vs 2,247.00 ms. The independent confirmation did not run.

The [protocol](benchmarks/observer-turn-59/protocol.md) locked the comparison before candidate timing. All 24 restore pairs qualified. The first July five-command window pair failed the host check. Load peaked at 34.50 for F, above the limit of 12. The next preflight waited 1,200.53 seconds for E and never saw an ending load at or below 10. The lowest was 19.09. Under the stop rule, the window screen is incomplete. None of the window timings qualify. That leaves the cost on subsequent turns unverified even though the functional five-command replays matched. Ten excluded restore pairs, one excluded window pair and the preflight timeout are in the [session log](benchmarks/observer-turn-59/raw/sessions.jsonl). No simulation command ran during the timed-out preflight.

## What changed in the measured candidate

* [Control E](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/8a7e857103e8db7ddc5f31f275a568f2fbe02107) contains the accepted Stage 5.8 runtime. The same machine remeasured it alongside F. The comparisons do not mix timings from different stages.
* [Candidate F](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7784b80236e7f2353e1d137a7ed0008ebca4c5ee) groups personnel checks within recruitment, training, development and reinforcement decisions. Roster changes between passes require a new read. Troops, available books, prices and stocks are read at the point of use. Automatic offices retain manual exclusions and tie ordering. Governor selection tests membership by walking the roster once.
* Filtered travel graphs can share directed base legs for the same catalog road and month within one strategy phase. Access, seasonal conditions, graph searches and resource tests stay separate. Daily movement reads weather after that day's update. An ice-free quotation window ends before orders can change the state. Validation indexes the roads once and still checks each journey's dates, identity, arithmetic and supply. Geometry copies retain detached lists. Tactical movement prices each terrain once per path search.
* [Retained revision](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/90d1b633d5585a542f65aa6d08a0b4a9779bebcc) restores E's game and test tree. Of 5,137 published files, only runtime/build.json and runtime/engine-manifest.json differed from the control export. The Python archive and WASM match E exactly. See the [retained build receipt](benchmarks/observer-turn-59/retained.json).

## Correctness

The [parity audit](benchmarks/observer-turn-59/parity.json) compares E and F with the archived control on 20 commands, five from each of turns 1, 181, 721 and 736. All 2,100 ordered AI entries matched by digest. So did the per-turn RNG state and draw count, save checksum, full browser-view checksum, 669 pages, 6,946 offers, 735 groups of fresh offers, rejection ordering and all 1,345 economic plans across 45,272 city rows. The July opening command still evaluated 1,910 offers. The checks also cover the [scalar supply comparison](benchmarks/observer-turn-59/differential.json) and [economic reference](benchmarks/observer-turn-59/shadow.json).

The 720-turn continuation and 180-turn opening matched byte for byte across both builds and [27 reloads](benchmarks/observer-turn-59/campaigns.json). Chromium desktop and touch recovery matched. Local checks ran 488 tests on each backend with five skipped on Python and none on Rust. The 47 evidence tests, Rust unit and integration tests, formatting, reproducible WASM build and 24,689 Python reference vectors passed. See [local results](benchmarks/observer-turn-59/local-F.txt) and [preflight corrections](benchmarks/observer-turn-59/preflight.md).

## Reading the result

Median restore time improved at all four checkpoints. The first-attempt median at 721 was 10.80 ms slower for F. The higher July maximum and interrupted consecutive comparison limit what these measurements establish. In separate instrumented July runs, domestic orders and faction settlement saved about 41 ms together. Transport scheduling remained the largest measured component and increased by 9.90 ms in that profile. Further work should investigate why fresh supply enumeration still takes about 412 ms in the instrumented worker. These profile costs include instrumentation and cannot be added to the uninstrumented median.

## Complete browser turns

282 timed commands across 70 completed browser sessions, including the host exclusions below. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands from that checkpoint.

### Screen

24 of 48 pairs qualified, covering 192 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | E median | F median | Change | First E | First F |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Restore 1 | 24 | 818.35 | 674.25 | -17.61% | 749.90 | 671.80 |
| Restore 181 | 24 | 832.40 | 766.05 | -7.97% | 837.00 | 761.30 |
| Restore 721 | 24 | 1,256.95 | 1,210.00 | -3.74% | 1,317.85 | 1,328.65 |
| Restore 736 | 24 | 1,297.35 | 1,225.80 | -5.52% | 1,282.30 | 1,180.05 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs E |
| --- | ---: | ---: | ---: | ---: | ---: |
| E | 1,297.35 | 1,431.35 | 2,133.90 | 2,247.00 | — |
| F | 1,225.80 | 1,339.22 | 1,762.30 | 2,676.10 | 6/6 |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E | 24 | 63.25 | 47.56 | 74.32 | 6.15 | 10.00 |
| F | 24 | 49.20 | 48.35 | 74.00 | 6.43 | 9.75 |

## Separate diagnostics

Native July 736 operation counts include generator resumes. Counts for the route iterator include its final exhaustion. A lookup can return an existing set. The browser timing runs had no such instrumentation.

| Function | E | F |
| --- | ---: | ---: |
| `domestic._owned_ids` | 632 | 77 |
| `domestic._present` | 623 | 57 |
| `travel._march_ids` | 2,195 | 951 |
| `winter_weather._movement` | 1,610 | 1,190 |
| `route_network.variants` | 36,428 | 4,136 |
| `route_hazards._json_numbers` | 52,177 | 27,266 |
| `battle_grid.movement_cost` | 9,026 | 73 |
| `treasures._present` | 13,037 | 1,757 |
| `facility_equipment.item` | 22,891 | 15,905 |
| `travel._known_routes` | 1,514 | 1,514 |
| `transport_candidates._city_routes` | 523 | 523 |
| `winter_forecast._project` | 755 | 755 |
| `faction_economy.plan` | 78 | 78 |

The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.

| Worker measurement in ms | E | F |
| --- | ---: | ---: |
| AI queue | 22.80 | 22.40 |
| arrivals | 95.70 | 87.40 |
| convoy movement | 14.30 | 14.00 |
| diplomacy | 11.50 | 11.40 |
| domestic orders | 57.70 | 37.60 |
| economic planning | 144.50 | 146.90 |
| faction settlement | 56.40 | 35.20 |
| military provisioning | 66.20 | 66.20 |
| offensive planning | 17.00 | 17.80 |
| other Python | 30.40 | 28.10 |
| other strategic AI | 144.10 | 139.30 |
| reinforcement | 13.20 | 12.00 |
| response encoding | 50.80 | 49.90 |
| transaction snapshot | 23.70 | 24.20 |
| transport scheduling | 546.50 | 556.40 |
| validation | 100.70 | 89.80 |
| view construction | 99.70 | 103.70 |
| view packing | 3.40 | 3.60 |
| enumeration_ms | 406.90 | 412.00 |
| abi_total_ms | 40.60 | 40.20 |
| copy_ms | 9.50 | 9.30 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| E | 2,090.78 | 281.06 | 281.06 | Pass |
| F | 2,061.83 | 281.06 | 281.06 | Pass |

## Separate five-turn diagnostic after the decision

After retaining E, I ran two further pairs per checkpoint with reversed order, the same load criteria and no retries. This separate exercise cannot select F or replace the interrupted screen. All 80 additional commands matched their saved-state and browser-view checksums, including sessions excluded for host load. Five of eight pairs met the load limits.

Only the window starting at 736 qualified in both orders. Its median total for 736–740 fell from 6,435.25 to 6,067.25 ms (5.72%). The last turn rose by 12.35 ms. Two samples per position are too few to establish an individual-turn trend. Turn 1, 181 and 721 each had only one eligible order, so their consecutive results remain inconclusive.

| Position | E median ms | F median ms |
| --- | ---: | ---: |
| 736 | 1,400.00 | 1,314.05 |
| 737 | 1,212.80 | 1,119.25 |
| 738 | 1,201.80 | 1,122.90 |
| 739 | 1,453.70 | 1,331.75 |
| 740 | 1,166.95 | 1,179.30 |

[Additional results](benchmarks/observer-turn-59/postdecision.json) · [All additional sessions](benchmarks/observer-turn-59/raw/postdecision.jsonl) · [Verification script](benchmarks/observer-turn-59/followup59.py)

To audit the supplemental data from a full clone, run `python3 -B docs/benchmarks/observer-turn-59/followup59.py` from the repository root. The script takes no arguments for offline verification. It checks the same preflight and session telemetry, both orderings and the full set of checksums against the original inputs. The original selection audit reads only the first session log.

## Verification and delivery

Both technical commits went through the full manually dispatched verification workflow. The final evidence commit adds reports, telemetry and hashes only. Delivery targets the development branch. No PR, release or deployment was requested for this study.

| Build | Commit | Full workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Observer candidate | [7784b802](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7784b80236e7f2353e1d137a7ed0008ebca4c5ee) | [Run 49194714195](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49194714195) | 34 | 3 |
| Retained runtime | [90d1b633](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/90d1b633d5585a542f65aa6d08a0b4a9779bebcc) | [Run 49204502759](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49204502759) | 34 | 3 |

[Offline verification and fresh replay instructions](benchmarks/observer-turn-59/REPRODUCE.md) · [Build identifiers](benchmarks/observer-turn-59/revisions.json) · [Export hashes](benchmarks/observer-turn-59/exports.json) · [Full results](benchmarks/observer-turn-59/results.json) · [SHA-256 inventory](benchmarks/observer-turn-59/SHA256SUMS)
