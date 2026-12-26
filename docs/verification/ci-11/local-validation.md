# Local checks

The control is 21ac44346ee7a99c6ff5adf1b25cc57c0f91d491. Its tree matches the earlier full run used for comparison. No gameplay, web assets, catalog, save data, sample scope or release workflow changed.

- The two Node scope/timing suites and 110 Python CI-tool tests passed. The checksum warning printed by the negative study tamper test is intentional.
- Playwright discovery used the pinned runner, exactly 86 cases per device. All 24 scoped group/device assignments matched the original scheduler.
- Two builds from identical game inputs and the same control SHA (full tree versus the web-build paths) produced the same 3,917 files and 1,996,031,059 bytes, verified by matching manifests and directory comparison. The content SHA-256 was d3c68e0d522514783f977a563a39d4d5ff3b9b427381b01bc4c807bd7194daa8. This is a comparison under the same identity, not the GitHub candidate manifest.
- Desktop and touch resupply tests passed on the reduced path set. The default configuration skipped its two opt-in courier cases. Both also passed with TK2_V211_BROWSER=1 in a separate targeted run.
- The first local reduced campaign fixture lacked game/assets/map-detail/eqc-0-0.webp. Two default-scenario export checks errored among 77 Python tests. Both passed after retaining the detail maps in every checkout. The corrective selection passed 16 Python and 151 Rust-backed tests. The final hosted runs exercise the full suite.
- For eight reduced campaign partitions, discovery in full and restricted file trees produced the same 3,624 test IDs and declared skip flags. Four partitions containing HTTP or web-export tests used a complete checkout. Both backends kept all 231 test modules. The two new CI tests account for the increase from 2,661 to 2,663 tests per backend.

## Local replay

Use the validated development tree, the pinned Rust toolchain, Node dependencies and Python. Run these commands from the project root.

```sh
npm ci --prefix tools/browser-tests --ignore-scripts
npm ci --prefix tools/web-runtime --ignore-scripts
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
node --test tests/test_remake_browser_scope.cjs tests/test_remake_browser_timings.cjs
PYTHONPATH=source:tests python3 -B -m unittest test_remake_ci_scope test_remake_ci_gate test_remake_ci_shards test_remake_ci_scoped_runner
for project in desktop-chromium touch-chromium; do
  GITHUB_ACTIONS=true node tools/browser-tests/verify-shards.mjs "$project"
done
```

The checkout fixture measures tracked content sizes by applying the actual non-cone patterns to an empty-blob Git repository with the same paths. Uncompressed source sizes differ from Git pack traffic and billed minutes. The two versions of the web build used identical game sources and runtime dependencies. Audit the actual workload from the job timestamps and case reports in this directory.
