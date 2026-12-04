# Transport forecast replay and browser timings

[PR #138](https://github.com/kai987/Three-Kingdoms2-King-mainland/pull/138) · [Source, methods and input checkpoints](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/91794a06186de1fb9157c3399fd9447c83cee570/docs/transport-route-forecast-reuse.md) · [CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/47342811802)

Native replay uses the same 227-02 / 850501 saved campaigns at turns 1, 181 and 721, and the same five next turns for both engines. The order digest contains all observed command-book charges and AI action reports in order, plus the resulting strategic orders. The prediction digest covers distinct requests and their actual results. Classifiers label outbound and return at identifiable paired call sites and keep other callers separate. Archive base 2195b3d94f6607f24fd76517a8609a92491f9a18.

Full browser turns were measured with the no-wait mode, fresh Chromium contexts, and the repository profiler on an Apple M1 Pro. The comparison uses the uninstrumented control samples. Each build ran each five-turn window twice in base/candidate/candidate/base order. P95 here is the maximum of ten samples.

| Turn | Base median (ms) | Candidate median (ms) | Base P95 (ms) | Candidate P95 (ms) |
|---:|---:|---:|---:|---:|
| 1 | 964.3 | 888.2 | 1228.9 | 1238.7 |
| 181 | 1633.9 | 1577.5 | 1708.1 | 1685.0 |
| 721 | 3136.3 | 3127.3 | 3857.6 | 3450.8 |

[Main CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/47345896758) and [Pages](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/47346745037) passed for `710c7f0a86bf6b287c3b843ac0fc782e0b297b0c`. Public save replay checksums are in [release.json](release.json).
