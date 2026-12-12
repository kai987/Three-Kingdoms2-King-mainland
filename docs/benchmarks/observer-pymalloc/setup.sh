set -e
. build/pyodide-42/env
cd build/pyodide-42
mkdir -p src
tar xzf ../pyodide-41/pyodide.tgz --strip-components 1 -C src
tar xzf ../pyodide-41/python.tgz
cat src/cpython/patches/*.patch | (cd Python-3.14.2 && patch -p1)
cp src/cpython/Setup.local Python-3.14.2/Modules/
mkdir -p libffi
ln -s "$PWD/../pyodide-41/static-libraries/python-3.14.2/include/python3.14" libffi/include
for lib in lzma sqlite3 zstd; do
 mkdir -p "$lib/dist"
 ln -s "$PWD/../pyodide-41/static-libraries/python-3.14.2/include/$lib" "$lib/dist/include"
done
cd Python-3.14.2
sed -i '' 's/^ac_cv_func_shutdown=no//' Tools/wasm/emscripten/config.site-wasm32-emscripten
emcc --version
embuilder build zlib bzip2
