# July observer turn 736

**The sub-second target remains open.** On an Apple M1 Pro, advancing the July 247 save from turn 736 to 737 took a median of 2,022.5 ms, down from 2,258.9 ms. Both builds used Chromium 156.0.8078.4, the local static web distribution, Pyodide and the shipping WASM engine.

## Single-turn latency

The input was the 227-02 scenario, seed 850501, SHA-256 `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`. The baseline was `57b8708a477c7d2b37906310a0757796117a5d8c`. Four independent Chromium sessions ran in baseline, candidate, candidate, baseline order. Each restored the same save six times. The measurement starts at the observer command and ends after the updated UI renders. Loading the save and verifying the resulting checksum occurred outside that interval.

| Build | Replays | Fastest (ms) | Median (ms) | Slowest (ms) | Below 1,000 ms |
|---|---:|---:|---:|---:|---:|
| Baseline | 12 | 2,175.8 | 2,258.9 | 2,483.5 | 0 |
| Candidate | 12 | 1,884.3 | 2,022.5 | 2,195.2 | 0 |

All 24 runs produced turn 737 with checksum `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`. Reproduce each session with `node tools/browser-tests/measure-saved-turn.mjs LOCAL_GAME_URL SAVE_JSON 6`.

## Four-save regression

Each row covers five **consecutive** turns, separately from the repeated single-turn experiment. The two builds matched on all full browser view hashes, committed saves, ordered AI operations and RNG states. The browser medians below come from the run with timing hooks disabled.

| Starting turn | Save SHA-256 | Baseline median (ms) | Candidate median (ms) | AI order entries checked |
|---:|---|---:|---:|---:|
| 736 | `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59` | 2,246.9 | 2,029.7 | 523 |
| 721 | `68b0c32a587bc80b42d4776a381844db895ce4fbc36f1e9ac6520988e4285479` | 2,366.7 | 2,002.6 | 534 |
| 181 | `9f7957dd718fb6ac3771c98b862c6f0c4d5d40aac9d3a3465ae620a4e746db80` | 1,515.8 | 1,349.6 | 533 |
| 1 | `c2c3395d13336fb3b92b65bf2941471284ba92b008ecf17a1e506cd5e23b39d1` | 917.6 | 868.4 | 510 |

Reproduce the browser comparison with `tools/browser-tests/profile-observer.mjs --decisions` and five turns per save. The ordered decisions and RNG checks use `tools/campaign-checkpoints/compare_supply_offers.py` on both revisions.

## Remaining time

On the instrumented July turn the strategic AI took 1,316.4 ms, including 584.7 ms of transport decisions and 301.0 ms of economic planning. State validation took 114.3 ms. The timing hooks were used only for attribution.

A separate WebAssembly build with Cython extensions for hot modules completed the same turn in 2,852.7 ms on one exploratory run, with the expected checksum. The candidate uses the existing Pyodide and WASM distribution.
