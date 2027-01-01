# CI 1.6 full workflow comparison

Freeze control e85f0c48bfe41cba012987cf220665e9bd1dc4bf. Use only full PR runs 53086562228, 53097830108, 53116146893 for timing calibration. The latter tested tree 3791c347b69847334c5815c862644e1b6dc43d25, now main. Optimize placement, test overhead and checkout inputs. No shipped runtime, publication, worker, job cap, timeout, retry, replay, diagnostic or test coverage reduction.

Use Web campaign checks (remake.yml, force_full=true and spot_only=false) on verification-only branches. Run three serial pairs AB, BA, AB with unchanged A and a single fixed B. Keep failed and unmatched attempts with reasons and usage separately. Replace an incomplete run with a fresh workflow. Do not discard slow successes or tune against evaluation receipts. If code must change, restart candidate sampling. Retain every browser case and title once per device, campaign file and unittest identity on both backends, declared skip identities, soak and parity gates. Permit new regression tests.

Measure full elapsed from run creation through completion and runner seconds summed over all executed jobs, including setup and teardown. Compare paired results, totals and medians. Continue the previous target of at least 5% lower medians on both measures. Separate measured performance from technical acceptance. No PR or deployment in this task.
