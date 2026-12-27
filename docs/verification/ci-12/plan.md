# CI 1.2 validation plan

Use [PR 158 full run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52028056452) as control. Its tested merge tree a67b011205a5d6f25e29a7739177b1148dcceddb matches main 3ed4206ef54522dbb6400c36e742983555fed857. The later push reused that run and is unsuitable as a full control. Baseline 1,469 seconds wall time and 17,175 successful job seconds.

- Exercise the existing geometry validator on both route manifests before the expensive jobs. Replay the stale passage input from 28f0af5d42aeedb773cec1df9fcb92247520fc0b and require rejection before fan-out. Keep the full compiler and all downstream checks.
- Store the candidate artifact without recompressing already compressed media. Compare ZIP levels 6, 0, 0, 6 on the same verified web output. Check every member against the source bytes, keep the release digest and path validation, and report both size and upload duration. Reject growth over 2%.
- Refresh per-backend module weights using successful runs 52012035859, 52014815807 and 52028056452, restricted to the current registry. Replay scheduling in isolation before validating the combined change. Historical projections are diagnostics only.

Require a complete manual verification on the development tree, preserving all original browser cases once per device, all campaign modules on both backends, the replay matrix, trace configuration and gates. Keep ten full browser jobs, six campaign shards per backend and existing parallel limits. Compare workflow creation to completion, summed job seconds, checkout and artifact steps and the last browser and campaign completions. Aim for lower elapsed time and runner usage. Include all attempts and explain queue effects. No publication.
