#!/bin/bash
set -e
. build/pyodide-42/env
case "$1" in
  L) extra=-flto ;;
  G) extra='-fprofile-instr-generate -Wl,--export=__llvm_profile_write_buffer -Wl,--export=__llvm_profile_get_size_for_buffer' ;;
  P) extra='' ;;
  *) exit 2 ;;
esac
cd build/pyodide-42/src
make -f ../../../docs/benchmarks/observer-compiler/link.mk runtime ARM="$1" "PROFILE_LINK=$extra"
