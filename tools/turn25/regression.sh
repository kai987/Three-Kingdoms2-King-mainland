set -e
for name in mian portrait_eras dialogue; do node "tests/test_remake_$name.cjs"; done
bash tools/frontier-clerks/regression.sh
