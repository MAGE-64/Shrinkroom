#!/bin/sh
set -eu
# Run from a fresh build directory, with the supplied source archive.
archive=$1
/usr/bin/tar -xf "$archive"
cd gpac-26.07.0
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PKG_CONFIG=/usr/bin/false
export MACOSX_DEPLOYMENT_TARGET=14.0
./configure --prefix=/usr/local --extra-cflags=-mmacosx-version-min=14.0 --extra-ldflags=-mmacosx-version-min=14.0 --isomedia-only --use-ffmpeg=no --use-ssl=no --use-sdl=no --use-jpeg=no --use-png=no --use-openjpeg=no --use-freetype=no --use-theora=no --use-vorbis=no --use-nghttp2=no --use-lzma=no
make -j4
mkdir -p ../GPAC/bin ../GPAC/lib
cp bin/gcc/MP4Box ../GPAC/bin/
cp bin/gcc/libgpac.dylib ../GPAC/lib/
install_name_tool -change /usr/local/lib/libgpac.dylib @loader_path/../lib/libgpac.dylib ../GPAC/bin/MP4Box
install_name_tool -id @loader_path/libgpac.dylib ../GPAC/lib/libgpac.dylib
codesign --force --sign - ../GPAC/bin/MP4Box
codesign --force --sign - ../GPAC/lib/libgpac.dylib
