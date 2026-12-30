#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
dst=build/m503/public/map507
mkdir -p "$dst"
cp docs/verification/map-507/atlas/* "$dst/"
