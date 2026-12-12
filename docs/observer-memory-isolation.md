# Stage 4.9 · Browser memory and the Stage 4.8 candidate

**Keep the Stage 4.6 game runtime.** Repeating July turn 736 from the same save, the Stage 4.8 candidate won all eight independent pairs. Its median fell from 1,595.30 to 1,495.70 ms, a 99.60 ms improvement (6.24%). That gain did not carry through every consecutive-turn window. The opening exceeded its allowed slowdown by 2.90 ms and the July window missed by 24.95 ms. One of the four memory pairs also exceeded the 10% limit.

**The earlier 22% memory increase did not repeat consistently.** Across 800 new observer turns the largest sampled RSS was 2,045.9 MiB on A and 2,026.2 MiB on B, 0.96% lower on B. The overall limit passed. The first browser in each pair had the higher peak, whether it used A or B. The median first-minus-second difference was 314.9 MiB immediately after load and 300.3 MiB at peak. In identical-build comparisons, the largest differences at the ready screen reached 293.8 MiB on A and 326.4 MiB on B.

Pair 2 exceeded the ceiling by itself. The candidate already used 303.7 MiB more after loading. The peak difference was 298.6 MiB, including a 202.3 MiB difference in renderer RSS. Conversely, from loaded to peak, B grew more in three pairs. Seven sessions ended below their loaded RSS, and B in pair 1 ended 1.44 MiB higher. Without controlling for host pressure and launch order, the process totals cannot identify a leak. The original Stage 4.8 decision stands. [Standalone memory study](benchmarks/observer-memory-isolation/memory-study.md)

The next useful comparison would run identical builds through 100 turns with a quiet start before **each browser launch**, measure live renderer and Python allocations on the same commands, and profile the two slower windows separately. Preserve the raw RSS ceiling.

A is the accepted engine at the start of this study. B is the unchanged [Stage 4.8 candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/69542701077c227d0f0f14127c269955c2b958f4). Every file in both original exports matched the pinned manifests. The game bundles differ in five Python modules. All measurements used local static exports in fresh Chromium processes on one Apple M1 Pro.

[Preregistered procedure](benchmarks/observer-memory-isolation/protocol.md) · [Data and independent checks](benchmarks/observer-memory-isolation/REPRODUCE.md) · [Machine-readable decision](benchmarks/observer-memory-isolation/results.json)

## Peak browser memory over 100 turns

RSS is the sum of resident bytes for the test browser and its child processes at one instant. It can include shared pages more than once. Each pair must stay within 10% for peak RSS and 20% for WASM capacity. The same limits apply to the highest observation across all runs. All comparisons use raw bytes.

| Run order | A peak MiB | B peak MiB | B vs A | A / B peak at command | A / B WASM MiB | Check |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| 1 · AB | 1,991.9 | 1,640.6 | -17.64% | 2 / 72 | 281.0 / 281.0 | Pass |
| 2 · BA | 1,690.7 | 1,989.3 | +17.66% | 1 / 4 | 281.0 / 281.0 | Fail |
| 3 · BA | 1,949.3 | 2,026.2 | +3.94% | 1 / 2 | 268.6 / 281.0 | Pass |
| 4 · AB | 2,045.9 | 1,743.8 | -14.77% | 7 / 2 | 281.0 / 281.0 | Pass |
| **Overall maxima** | **2,045.9** | **2,026.2** | **-0.96%** | — | 281.0 / 281.0 | Pass |

### Separating startup from play

Each column below is the median across four fresh 100-turn sessions in MiB. Peak growth is computed separately for each session before taking its median. A negative end difference means fewer resident pages at turn 100 than immediately after loading. The process group, JS heaps and WASM capacity overlap and should never be added together.

| Measurement | A | B |
| :--- | ---: | ---: |
| Empty page | 897.4 | 896.1 |
| Ready before the save | 1,769.2 | 1,670.8 |
| After loading | 1,949.3 | 1,812.9 |
| First command peak | 1,958.1 | 1,832.0 |
| Highest command peak | 1,970.6 | 1,866.6 |
| Peak minus loaded | 33.0 | 61.6 |
| Median peak of final ten commands | 1,363.9 | 1,483.1 |
| After command 100 | 1,269.9 | 1,465.7 |
| End minus loaded | -679.4 | -507.1 |
| Page JS high water | 131.4 | 144.8 |
| Worker JS high water | 21.3 | 21.3 |
| WASM high water | 281.0 | 281.0 |

### Same-build controls

Each row compares two separate launches of identical files, including a save load and one observer turn. Values are second launch minus first launch, in MiB. These short controls measure variability and have no vote in the acceptance test.

| Pair | Cold | Ready | Loaded | First peak | Renderer at ready |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 1 · AA | +62.4 | +88.5 | +43.7 | +56.1 | +49.9 |
| 2 · BB | +36.0 | +326.4 | -22.6 | -28.9 | +221.2 |
| 3 · BB | -25.4 | -7.1 | +37.5 | +16.0 | -8.3 |
| 4 · AA | +27.6 | +293.8 | +65.8 | +67.2 | +190.2 |

### Which processes accounted for the gap

B minus A, in MiB. Each contribution comes from that session’s own simultaneous group peak. A and B can peak on different turns. Other includes audio, storage and networking. None of the process groups was removed from the decision.

| Pair | Browser | Renderer | GPU | Other | Total at peak | Total at ready | Total after load |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 · AB | -54.5 | -182.9 | -38.7 | -75.2 | -351.3 | -232.5 | -479.1 |
| 2 · BA | +27.1 | +202.3 | +24.4 | +44.8 | +298.6 | +262.0 | +303.7 |
| 3 · BA | -0.2 | +91.9 | -14.3 | -0.4 | +76.9 | +71.8 | +42.8 |
| 4 · AB | -26.9 | -213.5 | -20.7 | -41.0 | -302.1 | -324.7 | -326.1 |

The host preflight waited 234 times for a quiet start. 13 recorded run endings exceeded the start load threshold. Readings at the endpoints do not guarantee quiet conditions throughout. The browser recorded 8,451 process-group samples across the long sessions. [Per-session breakdown](benchmarks/observer-memory-isolation/breakdown.json) · [Host readings](benchmarks/observer-memory-isolation/raw/host.jsonl)

## Independent full browser latency

The five-turn windows cover ten commands per build at each checkpoint. Negative changes mean faster commands. Loading and independent checksum verification were outside the timer. Simulation, validation, response processing, view reconstruction and rendering were timed without memory instrumentation.

| First turn | A median ms | B median ms | B vs A | Check |
| ---: | ---: | ---: | ---: | :--- |
| 1 | 701.55 | 729.45 | +3.98% | Fail |
| 181 | 1,081.55 | 1,007.65 | -6.83% | Pass |
| 721 | 1,504.90 | 1,461.45 | -2.89% | Pass |
| 736 | 1,431.65 | 1,499.55 | +4.74% | Fail |

The July window uses ten commands on each build. B was faster for six of the ten matched commands, but the pooled median was 67.90 ms higher. For example, the two paired readings for turn 737 went in opposite directions. B was 41.1 ms faster in the first pair and 352.0 ms slower in the second. These observations flag variability, without identifying a specific game operation as its cause. [Every timed window](benchmarks/observer-memory-isolation/raw/windows.jsonl)

For the separate July test, each timed command starts from the same turn 736 save. A five-turn window starting there includes four other turns. At 12 samples nearest-rank P95 equals the maximum.

| July round | Build | Restores | Median ms | Mean ms | P95 ms | Max ms | B wins |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Screen | A | 12 | 1,542.10 | 1,557.03 | 1,831.00 | 1,831.00 | — |
| Screen | B | 12 | 1,472.10 | 1,459.56 | 1,568.60 | 1,568.60 | 3/4 |
| Confirm | A | 24 | 1,595.30 | 1,631.35 | 1,894.20 | 2,152.60 | — |
| Confirm | B | 24 | 1,495.70 | 1,504.54 | 1,651.70 | 1,734.50 | 8/8 |

The last July comparison put B at +145.70 ms relative to the 1,350 ms engineering target and +495.70 ms relative to 1,000 ms.

## Behavior and delivery

- Fresh browser checks matched for all 2,100 ordered AI entries, 669 supply pages and 6,946 offers, including RNG, save and browser-view hashes. Both builds reproduced the original campaign checksums after 100 turns, three compact reloads, a scenario switch and restoration.
- Desktop and emulated-touch recovery matched for a normal command, missing employee, stale catalog, unknown response version and worker restart. These checks used browser emulation on the host. Public network startup and physical mobile hardware were outside this experiment.
- The earlier 720-turn and 180-turn native campaigns covered the same game code. Their archived streams, including 27 reloads, were rehashed and compared with the previous control. They were not rerun. [Verification inputs](benchmarks/observer-memory-isolation/inputs.json)
- Local checks passed for two process-reader tests, three protocol tests, 47 offline evidence tests and 78 Rust-backed cases. The Python backend passed 76 cases with two skips.
- [Full CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48989974178) on [technical revision 0c4e0cf7](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/0c4e0cf70240191eca06873f8b94fa0d036fac9c) completed with 34 successful jobs and 3 conditional skips. Subsequent changes contain evidence and documentation only. [Job records](benchmarks/observer-memory-isolation/ci.json) · [Local checks](benchmarks/observer-memory-isolation/local-checks.txt)
- [Evidence a1519c00](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/a1519c0082c64230282dfba088cc32d135fd4612/docs/benchmarks/observer-memory-isolation) · [SHA-256 manifest](benchmarks/observer-memory-isolation/SHA256SUMS) · [Original Stage 4.8 decision](observer-fresh-quotes.md)

The work was delivered on the development branch. Production was unchanged.
