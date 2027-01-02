## 0.7.10 runtime reuse

The included FFmpeg (11 files), GPAC (8), Python (668) and OSV2MKV (164) runtime trees are byte-identical to the signed 0.7.9 installation. Use the existing corresponding source archives, notices, and 0.7.9 deployment recipes below. No runtime codec selection or third-party binary changed.

0.7.10 内置上述第三方运行时与正式0.7.9逐文件SHA一致，继续使用以下对应源代码、许可与构建配方。

# Shrinkroom 0.7.9 corresponding runtime build records

FFmpeg / FFprobe 9.0.2 and GPAC 26.07.0 use the same exact existing upstream source archives and LGPL licenses as the earlier package, rebuilt with explicit macOS 14.0 compiler/linker deployment options. The project App and helpers target macOS 15.0. These rebuilt binaries are not identical to the old 0.7.6 or 0.7.8 binaries.

- FFmpeg source: ffmpeg-9.0.2.tar.xz, SHA256 8c3850283eb25fa026482078a04051e0be17347b09ef81a0849bec15a96e002e, official source https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz.
- GPAC source: gpac-v26.07.0.tar.gz, SHA256 57822c1a74dcb83d76ff1f671e1b4fae2e7614e8194a5adb9f20661e0e9421dd, existing identical upstream archive in the corresponding source package.
- Unmodified corresponding third-party source and license package, including the unchanged Python and OSV2MKV source and notices: [Shrinkroom-0.7.6-ThirdParty-Source-and-Licenses.zip](https://github.com/MAGE-64/Shrinkroom/releases/download/v0.7.6/Shrinkroom-0.7.6-ThirdParty-Source-and-Licenses.zip), SHA256 d4316874c0b2f61a70d1dc58ab237efbb5ba27371feb14671ab02a6fd67e39c9. This is the original existing source package; it does not describe the new deployment settings. Use the updated recipes in this directory for 0.7.9, and place verified corresponding source archives next to the scripts as documented.
- SDK macOS 27.3; explicit MACOSX_DEPLOYMENT_TARGET=14.0 and -mmacosx-version-min=14.0 compile and link flags; no private data/source paths in these public observation records. GPAC observed local build paths were normalized to placeholders without changing recorded options. Actual logs remain private.
- New binary SHA256: ffmpeg a4596397df1b05753cd44a4de14f2b0d7192536dddb0c08c704de747f90f7bde; ffprobe f2ecf040b5562b442886191940abd5f07a0fb33215bba43843eb257f59b50693; MP4Box f4ae5fdfd655acb8dd15d70916d09d804f2dde6af499fe7298e60a933d6abd3c; libgpac.dylib fb94b0aac78a6c24dae55cfaec49e6f3b2525e7f72ca10004d00687432c353eb.
- The new and previous decoder/encoder inventory names exactly match; original disabled decoder selections and excluded software encoders remain excluded. No additional patent or product license is granted. See repository LICENSE-STATUS.md and THIRD_PARTY_NOTICES.txt.

0.7.9重编仅改变最低系统构建目标，不改变已有源代码版本、编解码器选择或许可证边界。对应原源码许可包继续使用上文准确链接和SHA，新版构建配方、配置、清单与二进制摘要见本目录。
