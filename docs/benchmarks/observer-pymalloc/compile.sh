set -e
. build/pyodide-42/env
cd build/pyodide-42
cp -cR Python-3.14.2 "$1"
cd "$1"
case "$1" in
 B) flag=--without-pymalloc ;;
 C) flag=--with-pymalloc ;;
esac
CONFIG_SITE=./Tools/wasm/emscripten/config.site-wasm32-emscripten READELF=true emconfigure ./configure \
 CFLAGS="-O2 -g0 -fPIC -fwasm-exceptions -sSUPPORT_LONGJMP=wasm -DPY_CALL_TRAMPOLINE" \
 CPPFLAGS="-sUSE_BZIP2=1 -sUSE_ZLIB=1" PLATFORM_TRIPLET="wasm32-emscripten" \
 "$flag" --disable-shared --disable-ipv6 --enable-big-digits=30 --enable-optimizations \
 --host=wasm32-unknown-emscripten --build="$(./config.guess)" --prefix=/root/repo/cpython/installs/python-3.14.2 \
 --with-build-python="$(which python3.14)"
make regen-frozen
sed -i '' '/^MODOBJS=/s/$/ $(LIBMPDEC_OBJS) $(LIBEXPAT_OBJS)/' Makefile
emmake make CROSS_COMPILE=yes libpython3.14.a -j5
