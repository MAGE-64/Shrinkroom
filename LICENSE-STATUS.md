# License scope / 许可范围

Project-owned source code and documentation in this source-only candidate are licensed under the MIT License, Copyright (c) 2027 MAGE-64, as authorized by the copyright owner. See `LICENSE`. Third-party projects and components retain their own copyright and license terms, as described in `THIRD_PARTY_NOTICES.txt`. The MIT license does not grant third-party codec patents, trademarks, proprietary Apple ProRes product authorization, Apple Developer ID signing, notarization, or rights in DaVinci Resolve.

本项目自有源代码和文档由权利人选择 MIT 许可，版权声明为 Copyright (c) 2027 MAGE-64。第三方项目和组件保留其各自许可，不以 MIT 覆盖。此候选仅含审查后的源码与文档，不包含编译后的应用、DMG、ZIP、编解码器、达芬奇程序或用户资料。公开二进制下载、专利与产品授权仍须完成独立审查。项目源码许可的确定不等于公开发行二进制许可。

MIT license reference: https://opensource.org/license/mit

## 编解码许可声明 / Codec licensing notice

缩印室的 H.264、HEVC（H.265）和 ProRes 视频编码工作流调用 macOS 自带的 VideoToolbox 硬件能力，正常工作流禁止软件视频编码回退。这仅表示使用设备已有能力，不代表本项目向用户授予任何额外编解码专利权利、商标许可或 Apple ProRes 产品授权。用户需自行确保其具体用途具有适用的权利；本声明不排除、限制或转嫁发行方依法应履行的义务。完整公开二进制分发授权尚未确认，当前源码发布不含安装包或编解码器二进制。

Shrinkroom's H.264, HEVC (H.265), and ProRes video encoding workflows call the macOS-provided VideoToolbox hardware capabilities, with software video encoding fallback disabled. This uses existing device capabilities and grants no additional codec patent rights, trademark permissions, or Apple ProRes product authorization. Users must ensure their intended use is appropriately authorized; this notice does not exclude, limit, or shift any legal obligations of the distributor. Full public binary distribution clearance is not yet confirmed; the source-only repository contains no installer or codec binaries.

### Qualified candidate FFmpeg capability inventory / 本机候选 FFmpeg 能力清单

The separately staged FFmpeg 9.0.2 binary (SHA-256 `8625b2e57ce36cd94c015a223a3fc97f06d86b54dd29fee0de691d82058c8ae6`) was inspected with `-encoders`, `-decoders`, and `-buildconf`; that binary is **not** in this source repository. Build flags include `--disable-gpl --disable-nonfree --disable-autodetect --disable-network --enable-videotoolbox --enable-audiotoolbox --enable-static --disable-shared`. These flags are not a patent-clearance determination.

| Codec | Encoders present in qualified binary<br>候选二进制含有的编码器 | Decoders present<br>含有的解码器 |
|---|---|---|
| H.264 | `h264_videotoolbox` only; no native software H.264 encoder<br>仅硬件 | `h264` native software |
| HEVC | `hevc_videotoolbox` only; no native software HEVC encoder<br>仅硬件 | `hevc` native software |
| ProRes | `prores_videotoolbox`; native software `prores`, `prores_aw`, `prores_ks` | native `prores`, `prores_raw` |
| AAC | native software `aac`; system `aac_at` | native `aac`, `aac_fixed`, `aac_latm`; system `aac_at` |

Actual application behavior: video output uses the explicit VideoToolbox encoder with `-allow_sw 0`, including OSV and supported RAW export paths. Ordinary audio tracks are copied, not re-encoded; standalone software ProRes and AAC encoder capabilities are present but not selected for the normal application workflows. Native software decoding can be used for input processing and technical decode checks. The bundled build therefore cannot be accurately represented as containing *only* macOS system codecs or as free of software codec distribution considerations. No existing codec functionality was removed during this audit; the software decoder/encoder presence and third-party patent/product authorization remain binary release considerations.

实际应用：视频输出明确指定 VideoToolbox 且 `-allow_sw 0`（含 OSV 和已实现的 RAW 导出）。普通流程复制原音轨；存在的独立软件 ProRes/AAC 编码器未被正常应用工作流选用。输入处理和技术解码检查可能调用 FFmpeg 原生软件解码器。不能把候选二进制描述为「只有系统编解码器」或据此宣称免专利/分发义务。本次只记录真实能力及风险，未擅自移除编解码能力。完整公开二进制授权须另行判断。
