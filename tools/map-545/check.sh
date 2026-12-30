#!/bin/bash
set -eo pipefail
for f in tests/test_remake_{map*,rim,world_chart}.cjs; do
    echo "$f"
    node "$f"
done
