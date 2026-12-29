#!/bin/bash
# Use a fresh directory outside the repository, and the checkout of the tested code.
set -euo pipefail
evidence=$(cd "$(dirname "$0")" && pwd)
base=d44d38f352e169ed5a101d9f1b31143ff014e1dd
dev=9ef160fac4bd36333705539e51b56043b447dc5f
tmp=$(mktemp -d)
echo "Working copies and products under $tmp"
for kind in full web-build resupply-ui campaign-rules; do
  ref=$base
  if [ "$kind" = campaign-rules ];then ref=$dev;fi
  git worktree add --detach --no-checkout "$tmp/$kind" "$ref"
  if [ "$kind" != full ];then
    git show "$dev:.github/workflows/web-checks.yml" | python3 -c '
import sys
name=sys.argv[1]
text=sys.stdin.read().split("\n  "+name+":\n",1)[1]
if name == "campaign-rules":
    block=text.split("RULE_PATHS: |",1)[1].split("    steps:",1)[0]
else:
    block=text.split("sparse-checkout: |",1)[1].split("      - uses:",1)[0]
print("\n".join(block.split()))' "$kind" | git -C "$tmp/$kind" sparse-checkout set --no-cone --stdin
  fi
  (
    cd "$tmp/$kind"
    git checkout
    case "$kind" in
      resupply-ui)
        npm ci --prefix tools/browser-tests --ignore-scripts
        bash "$evidence/supply.sh"
        TK2_V211_BROWSER=1 bash "$evidence/supply.sh"
        ;;
      campaign-rules)
        npm ci --prefix tools/web-runtime --ignore-scripts
        PYTHONPATH=source:tests:tools/ci MARCH_CORE_BACKEND=python python3 -B -m unittest test_remake_{ci_shards,equipment_icons,original_ui_assets,civil_portrait_static,site_icon,effect_assets,battle_assets,battle_markers,battle_enhanced_static,battlefields,battlefield_bindings,siege_assets,map_presentation,audio_assets}
        ;;
      *)
        npm ci --prefix tools/web-runtime --ignore-scripts
        GITHUB_SHA="$base" python3 -B game/build_web.py --output build/web
        python3 -B tools/ci/gate.py artifact --root build/web --head "$base" >"$tmp/$kind.sha"
        ;;
    esac
  )
done
cmp "$tmp/full.sha" "$tmp/web-build.sha"
