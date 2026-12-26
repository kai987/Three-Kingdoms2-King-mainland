# Browser scheduling results

[Full PR control](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51970041580) and [full verification on the development branch](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51986724174) both passed on their first attempts. Each had 36 successful jobs, six conditional skips and exactly 86 cases per device. The [change](https://github.com/kai987/Three-Kingdoms2-King-mainland/compare/7c16af675cbe7f04db845306281ae90be04c71ff...baafb6145f24951a2ea1b4a7a7d451b2946a8705) affects CI scheduling, regression tests and documentation only. See the [measurement plan](plan.md).

| Measurement | Control | Candidate | Change |
| --- | ---: | ---: | ---: |
| Workflow creation to completion | 31m 39s | 26m 16s | −17.01% |
| Longest browser execution step | 24m 30s | 19m 36s | −20.00% |
| Sum of eight browser job durations | 8,623 s | 8,058 s | −6.55% |
| Sum of all successful job durations | 17,448 s | 16,581 s | −4.97% |
| Last campaign rule shard finished after | 19m 19s | 19m 39s | +1.73% |
| Browser cases in single-worker jobs | 86 | 23 | −63 cases |

The three long cases still run serially for each device. Other cases can use both workers across three jobs per device. The final gate verified all cases. No scenario, seed, retry policy, timeout, test, runner slot or verification requirement changed. The campaign-rule matrix was unchanged and finished 20 seconds later. Both workflows still waited for Chromium. This run met all three time targets. Job sums include setup and teardown and do not measure billed minutes. Runner variability, queues and different workflow events limit attribution from one comparison.

## Reproduce

Run these commands in this directory with Python 3.11 or newer, with assertions enabled.

```sh
shasum -a 256 -c SHA256SUMS
python3 -B compare.py 51986724174 | diff -u results.json -
```

Each result array contains control seconds, candidate seconds and percentage change. The last array uses case counts. The two numbered JSON files retain public run and job timestamps and the selected execution step. Files ending in `-browser.json` are the original summary artifacts. The comparison requires identical job conclusions and case IDs, projects and titles with one passing execution per case. The PR ran on GitHub's temporary merge commit bff390e4, whose tree afeee1d1 matches main 7c16af67. The candidate ran on baafb614. Commit values in the job exports distinguish the PR head and the tested tree.

While the artifacts are still available, the source files can be regenerated in an empty directory with a copy of `collect.py` using authenticated GitHub CLI access and `python3 collect.py 51970041580 51986724174`. Offline comparison requires no network access.

Local validation passed both Node scope and timing suites and the 108 Python CI-tool tests. The first local invocation lacked the native march core. Building it with Rust 1.93.0 and running the same suites again resolved the setup error. Playwright discovery covered both full projects and a scoped run. The 24 scoped group and device combinations kept their prior assignments.
