#!/bin/bash
set -e
. build/pyodide-42/env
work=$PWD/build/pyodide-43
case "$1" in
  L) flags=-flto ;;
  G) flags=-fprofile-instr-generate ;;
  P) flags="-fprofile-instr-use=$work/train.profdata -Werror=profile-instr-out-of-date" ;;
  *) exit 2 ;;
esac
cd build/pyodide-42
test ! -e "$1"
cp -cR B "$1"
cd "$1"
# Keep the identical configured tree, generated headers and extension list.
python3 - <<'PY'
from pathlib import Path
root=Path.cwd()
p=root/'Makefile'
p.write_text(p.read_text().replace(str(root.parent/'B')+'\n',str(root)+'\n'))
for obj in root.rglob('*.o'):
    obj.unlink()
for name in ('libpython3.14.a','pyodide.asm.mjs','pyodide.asm.wasm'):
    (root/name).unlink(missing_ok=True)
PY
emmake make CROSS_COMPILE=yes "CFLAGS=$flags" libpython3.14.a -j5
