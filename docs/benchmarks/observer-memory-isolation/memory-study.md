# Stage 4.9 · Memory study

**Keep the Stage 4.6 game runtime.** The largest observed browser RSS was 2,045.9 MiB for A and 2,026.2 MiB for B, 0.96% lower for B. The overall ceiling passed. The per-pair safety check did not. In pair 2, B peaked 17.66% above A, beyond the 10% limit. Both builds reached the same maximum WASM capacity of 281 MiB. No observation was dropped, normalized away or repeated.

**Launch order tracked the discrepancy more closely than build identity.** The first browser in every long pair had the higher peak. It ran A twice and B twice. The median first-minus-second gap was 300.3 MiB at peak and 314.9 MiB after loading, before either build advanced that save. Within pair 2 the candidate already used 303.7 MiB more after loading. Its extra use from load to peak was 5.1 MiB smaller than the control’s. Renderer processes accounted for 202.3 MiB of the 298.6 MiB gap at the two group peaks.

Two identical B launches differed by 326.4 MiB at ready. Two identical A launches differed by 293.8 MiB. Variation of this scale can arise without changing the game. The earlier Stage 4.8 experiment remains rejected on its recorded evidence. No process-type breakdown was available for that earlier gap.

**Post-load growth still deserves attention.** From the loaded snapshot to peak, the median increase was 33.0 MiB on A and 61.6 MiB on B. B grew more in three pairs, including one run that started much lower and reached its peak at command 72. Growth varied by session. After 100 commands, seven sessions were below their respective loaded RSS. The remaining session, B in pair 1, ended 1.44 MiB above its loaded RSS. Four pairs cannot isolate a causal leak or rule one out. Host activity also varied after the quiet starts.

For a future trial, inspect renderer allocations and live Python objects on the same checkpoint before the first command, at the initial peak, and during sustained play. Include longer idle gaps between browser launches and identical-build 100-turn controls to measure order effects. Keep absolute RSS limits independent of the load-adjusted diagnostics.

A is the accepted engine at the start of this study. B is the unchanged [Stage 4.8 candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/69542701077c227d0f0f14127c269955c2b958f4). Every file in both original exports matched the pinned manifests. The game bundles differ in five Python modules. All measurements used local static exports in fresh Chromium processes on one Apple M1 Pro.

[Preregistered procedure](./protocol.md) · [Data and independent checks](./REPRODUCE.md) · [Machine-readable decision](./results.json)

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

The host preflight waited 193 times for a quiet start. 8 recorded run endings exceeded the start load threshold. Readings at the endpoints do not guarantee quiet conditions throughout. The browser recorded 8,451 process-group samples across the long sessions. [Per-session breakdown](./breakdown.json) · [Host readings](./raw/host.jsonl)

## Verify these measurements separately

[Raw data](raw/) · [Memory results](memory-results.json) · [Measurement tool CI](ci.json)

From the root, use Python 3.11 or later with assertions enabled.

```sh
e=docs/benchmarks/observer-memory-isolation
python3 -B "$e/verify.py" memory | diff - "$e/memory-results.json"
python3 -B "$e/breakdown.py" | diff - "$e/breakdown.json"
```

Host counts in this study cover only startup and memory trials. The complete benchmark report covers latency and recovery as separate checks.
