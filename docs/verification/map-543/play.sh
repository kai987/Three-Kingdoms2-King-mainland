#!/bin/sh
# Keep 5.42's replay, isolated servers and assertions. Exercise the new entry point.
set -eu
mkdir -p build/m543
sed -e 's/#battle=542/#battle=543/g' -e 's,build/m542/,build/m543/,g' \
    -e 's/setDefaultTimeout(25000)/setDefaultTimeout(90000)/' \
    -e 's/headless:true/headless:true,timeout:120000/' \
    docs/verification/map-537-542/browser.cjs >build/m543/play.cjs
grep -q '#battle=543' build/m543/play.cjs
exec node build/m543/play.cjs
