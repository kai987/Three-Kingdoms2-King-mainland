#!/bin/bash
# Run from a disposable checkout on macOS. Require the pinned SDK and Python.
set -eu
d=build/pyodide-42
e=docs/benchmarks/observer-pymalloc
lib=build/pyodide-41
test ! -e "$d"
mkdir -p "$d" "$lib"
cp "$e/env.sh" "$d/env"
cp "$e/link.mk" "$d/link.mk"
test "$(build/cython-pilot/venv/bin/python3.14 --version)" = "Python 3.14.2"
grep -qx '"5.0.3"' build/cython-pilot/emsdk/upstream/emscripten/emscripten-version.txt
fetch() {
  if [ ! -f "$lib/$1" ]; then
    curl --fail --location --retry 2 -o "$lib/$1" "$2"
  fi
}
fetch python.tgz https://www.python.org/ftp/python/3.14.2/Python-3.14.2.tgz
fetch pyodide.tgz https://codeload.github.com/pyodide/pyodide/tar.gz/refs/tags/314.0.7
fetch libs.tbz https://github.com/pyodide/pyodide/releases/download/314.0.7/static-libraries-314.0.7.tar.bz2
(cd "$lib" && shasum -a 256 -c "../../$e/inputs.sha256")
test ! -e "$lib/static-libraries"
tar xjf "$lib/libs.tbz" -C "$lib"
bash "$e/setup.sh"
bash "$e/count.sh"
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_web.py --out "$d/site-A" > "$d/A.json"
for arm in B C; do
  bash "$e/compile.sh" "$arm" > "$d/$arm.log" 2>&1
  bash "$e/link.sh" "$arm" > "$d/link-$arm.log" 2>&1
  python3 -B "$e/export.py" "$d" "$arm"
done
for arm in A B C; do
  node "$e/identity.mjs" "$d/site-$arm" > "$d/smoke-$arm.log"
done
python3 -B "$e/builds.py" "$d"
