set -eu
for n in app strategy portraits i18n lineage;do node --check game/$n.js;done
for n in i18n_runtime library_status i18n_batches lineage strategy portraits diplomacy_ui officer_controls; do echo "RUN $n"; node "tests/test_remake_$n.cjs";done
