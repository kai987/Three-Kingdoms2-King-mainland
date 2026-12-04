# Late spectator turn timing and parity

Base `710c7f0a86bf6b287c3b843ac0fc782e0b297b0c`, candidate `20057cf1ac91b74e2c61f913d73c3d6c289d6936`. [PR #139](https://github.com/kai987/Three-Kingdoms2-King-mainland/pull/139).

[Public source saves](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/de4a8a9242291d878a3074c415ec4a98c6388220/validation/v3085/raw/long/227-02-850501). Use offsets 000, 180 and 720. For the extra summer case, place the decompressed 720 save at `build/study/inputs/720.json` and run `PYTHONPATH=source MARCH_CORE_BACKEND=rust python3 -B summer.py` at the base revision. Save input hashes are in the receipts. The first three reference traces are reused from PR #138. Its tested final source tree matches the base tree.

Each build advances five consecutive turns per checkpoint in Chromium with no wait. The project browser profiler takes the control timings in an uninstrumented replay. Each window is repeated twice per build, in base/candidate/candidate/base order, with new browser contexts. The native replay compares each turn’s AI/command trace, RNG, save and view hashes. Run `python3 result.py` here to recompute the timings and check all receipts. Native profiles include instrumentation overhead. profile.log is the original CPU profile and profile2.log is an intermediate optimization profile.

| Starting turn | Base median (ms) | New median (ms) | Median reduction | Base mean (ms) | New mean (ms) |
|---:|---:|---:|---:|---:|---:|
| 736 | 3605.8 | 2993.1 | 17.0% | 3694.2 | 3112.3 |
| 721 | 3123.6 | 2493.4 | 20.2% | 3002.0 | 2508.9 |
| 181 | 1600.2 | 1538.5 | 3.9% | 1616.9 | 1526.9 |
| 1 | 912.4 | 970.0 | -6.3% | 940.8 | 977.6 |

Production merge `cda6384fdf9d09818157aff1117fb26f0451b568`. Public save replay receipts are in [release.json](release.json).
