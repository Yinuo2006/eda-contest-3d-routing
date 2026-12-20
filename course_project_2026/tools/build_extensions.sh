#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${OPENROAD_SRC:?Set OPENROAD_SRC to the matching public SDK source}"
mkdir -p native
CXX=${CXX:-c++}
flags=(-std=c++20 -O3 -fPIC -shared "-I$OPENROAD_SRC/include" "-I$OPENROAD_SRC/src/grt/include" "-I$OPENROAD_SRC/src/odb/include" "-I$OPENROAD_SRC/src/utl/include")
read -r -a tcl_flags <<< "$(pkg-config --cflags tcl)"
"$CXX" "${flags[@]}" "${tcl_flags[@]}" extensions/native_bulk/runtime636.cpp -o native/runtime636.so
"$CXX" "${flags[@]}" "${tcl_flags[@]}" extensions/native_inline/runtime631.cpp -o native/runtime631.so
sha256sum native/*.so
