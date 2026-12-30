#!/bin/bash
# Only finished artifacts, never copy live build trees or symlinks.
set -eu
b=${1:?Provide the measurement directory}
a=docs/verification/relief35/archive
mkdir -p "$a/logs"
for part in raw correction trace probes replay settled controls liquidation extended retry shortfalls rear rear-cash live live-cash; do
  cp -R "$b/$part" "$a/"
done
for part in first relief final market cash-extra repair island speed-extra; do cp "$b/$part.patch" "$a/"; done
for file in speed-first.json speed-final.json speed-late.json turn99.json.gz diagnose.py late-control.json late-trial.json; do cp "$b/$file" "$a/"; done
for name in long correction1 correction2 prev-verified controls cash settled probe inspect replay extended retry late-create wasm relief-tests emergency-retest accepted-focus accepted-check recheck-routes short-18402 short-20810 rear rear-cash live-210 live-207 live-cash-210 live-cash-207 paired island-tests final-focus final-relief speed-first speed-final speed-late; do
  case "$name" in
    correction1) file=replay207a;;
    correction2) file=replay207b;;
    *) file=$name;;
  esac
  cp "$b/$file.log" "$a/logs/"
done
for name in control suite; do cp "$b/accepted-suite/$name.log" "$a/logs/"; done
# The historical failing assertion dumps an entire game catalog. Preserve it losslessly.
for name in reference-routes first-focus focus focus-final physical physical-final new retest check; do
   gzip -nc "$b/$name.log" >"$a/logs/$name.log.gz"
done
