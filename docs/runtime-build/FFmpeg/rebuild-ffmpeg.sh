#!/bin/sh
# Rebuild the separately distributed FFmpeg/FFprobe command-line programs.
# Source: https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
src="$base/ffmpeg-9.0.2.tar.xz"
printf '%s  %s\n' 8c3850283eb25fa026482078a04051e0be17347b09ef81a0849bec15a96e002e "$src" | shasum -a 256 -c
work=$(mktemp -d /tmp/shrinkroom-ffmpeg-rebuild.XXXXXXXX)
cd "$work"
tar -xf "$src"
cd ffmpeg-9.0.2
export MACOSX_DEPLOYMENT_TARGET=14.0
./configure --cc=clang --extra-cflags=-mmacosx-version-min=14.0 --extra-ldflags=-mmacosx-version-min=14.0 --disable-autodetect --disable-gpl --disable-nonfree --disable-ffplay --disable-doc --disable-debug --disable-network --enable-videotoolbox --enable-audiotoolbox --disable-shared --enable-static --disable-encoder=prores,prores_aw,prores_ks,aac --disable-decoder=h264,hevc,prores,prores_raw,aac,aac_fixed,aac_latm
make -j 4 ffmpeg ffprobe
printf 'Rebuilt executables: %s/ffmpeg and %s/ffprobe\n' "$PWD" "$PWD"
