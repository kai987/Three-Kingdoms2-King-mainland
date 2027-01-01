#!/bin/bash
# Run in each clean checkout after installing tools/browser-tests dependencies.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
file=$(mktemp)
trap 'rm -f "$file"' EXIT
for profile in 0 1; do
  TK2_V211_BROWSER=$profile PATHLOG=$file node tools/browser-tests/node_modules/@playwright/test/cli.js test \
    --config tools/browser-tests/resupply.config.mjs --trace on --reporter="list,$here/trace-paths.cjs" >&2
done
LC_ALL=C sort -u "$file"
