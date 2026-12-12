set -e
. build/pyodide-42/env
emcc -O2 -fPIC -sSIDE_MODULE=2 -Ibuild/pyodide-41/static-libraries/python-3.14.2/include/python3.14 docs/benchmarks/observer-pymalloc/count.c -o build/pyodide-42/count.so
