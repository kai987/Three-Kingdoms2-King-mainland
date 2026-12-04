#!/usr/bin/env bash
set -euo pipefail
exec python3 -B tools/ci/verify_study.py wudu "$@"
