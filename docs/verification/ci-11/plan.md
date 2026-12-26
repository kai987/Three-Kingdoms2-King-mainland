# CI 1.1 measurement plan

Compare against [51986724174](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51986724174), a complete manual run of baafb614. Its tree fd20324a06c1fbfb14b5dd020742b0eb95b25ec1 matches main 21ac44346ee7a99c6ff5adf1b25cc57c0f91d491. Baseline elapsed time was 1,576 s and successful jobs consumed 16,581 runner-seconds.

Keep all eight Chromium jobs, the single-worker safety group per device, both opening batches, all six campaign shards per backend, replay durations, test discovery, timeouts, retries, tool versions and publication gates. Review full-only per-device medians from 51939685025, 51970041580 and 51986724174. Separate the expensive deployment, siege and Three Visits cases on parallel workers. Preserve scoped assignments. Reduce checkout volume using explicit job inputs and keep complete sources for asset validation.

Require the same browser IDs and titles exactly once per device (172 executions), all 231 registered Python modules on both backends and no missing existing tests. Compare checkouts with complete sources and verify identical web output for the same commit. Check the schedule and checkout changes separately offline. Measure their combined effect on a full development-branch workflow_dispatch with force_full enabled and the sample disabled. No publication. Target 20–23 minutes, aim for lower total runner usage and retain only a passing run that improves both measures. Report queue effects, failures, retries and extra evidence separately. Use creation to completion for wall time and sum job execution times for runner use. Neither implies exact billing or a repeatable guarantee.

## Follow-up after the first full run

[51999249026](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51999249026) passed coverage but took 1,798 s and 15,943 runner-seconds. Keep it as a failed time comparison. In 51939685025, 51970041580, 51986724174 and 51999249026, 46 desktop and 51 touch scenarios ran under both worker counts. The median per-case ratio of two-worker to one-worker durations was 1.31 and 1.27 respectively. These observations include host variation.

Retain the same control and thresholds. Change only the estimate for measured ordinary scenarios placed on the single-worker shard, to 80% of the reviewed weight (a conservative 1.25 ratio). Leave the three serial-only scenarios, unseen cases and scoped jobs unchanged. Report the second full run separately including queue time. Keep the first attempt and compare both with the original control.
