set -e
. build/pyodide-42/env
cd build/pyodide-42/src
make -f ../link.mk runtime ARM="$1"
