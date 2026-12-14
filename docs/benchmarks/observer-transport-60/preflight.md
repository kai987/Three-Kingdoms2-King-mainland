# Stage 6.0 development checks

Two draft fixtures for the new ordered rejection test failed before the candidate was frozen. The first ran in the city phase, so its mock expected a source filter on a path that does not take one. The second dirtied the destination, correctly forcing all its sources to refresh. The corrected test runs in the AI phase and dirties only a distinct source. It verifies multiplicity and the cached-then-fresh ordering. The production selection rule did not change in response.

The targeted fresh-group selection ran six tests on each backend, including the existing fresh check. The broader suites ran again on the frozen candidate. The control was rebuilt from the accepted development commit, and its four browser receipts and both recovery exercises matched the previous stage's E receipts.

The first comparison of the independent scalar run with the browser failed on the first turn identifier. The scalar harness writes the checkpoints in ascending order. The browser runs 736, 721, 181 and 1. The verifier now aligns only those reference records by turn, checks equal lengths and compares every turn, save checksum and RNG record. No raw records or within-turn action order changed. Rerunning the full verifier on the same inputs passed.

## Post-decision timing plan

The original two-hour admission period ended with zero timed commands. The stop rule retains E. The separate diagnostic60 script will run against the same two verified builds after the decision, with a minute of quiet before it starts. It uses the identical four restores and five-command window sessions in six balanced blocks at each of the four checkpoints, identical session limits and retry rules. It preserves all attempts in raw/postdecision.jsonl and checks every completed command. It has no confirmation, selection or retention step. No result from this run can replace the scored data or enable candidate code.

Use the original prepared sites and saves. In a full clone run python3 -B docs/benchmarks/observer-transport-60/diagnostic60.py without arguments for offline verification. A fresh measurement needs the same preconditions, including the original failed screen and retained.json, a new empty post-decision output location and the same loopback ports. Pass the output and save directories as the two positional arguments.
