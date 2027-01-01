# License scope / 许可范围

Project-owned source code and documentation in this source-only candidate are licensed under the MIT License, Copyright (c) 2027 MAGE-64, as authorized by the copyright owner. See `LICENSE`. Third-party projects and components retain their own copyright and license terms, as described in `THIRD_PARTY_NOTICES.txt`. The MIT license does not grant third-party codec patents, trademarks, proprietary Apple ProRes product authorization, Apple Developer ID signing, notarization, or rights in DaVinci Resolve.

本项目自有源代码和文档由权利人选择 MIT 许可，版权声明为 Copyright (c) 2027 MAGE-64。第三方项目和组件保留其各自许可，不以 MIT 覆盖。此候选仅含审查后的源码与文档，不包含编译后的应用、DMG、ZIP、编解码器、达芬奇程序或用户资料。公开二进制下载、专利与产品授权仍须完成独立审查。项目源码许可的确定不等于公开发行二进制许可。

MIT license reference: https://opensource.org/license/mit

## 编解码许可声明 / Codec licensing notice

缩印室的 H.264、HEVC（H.265）和 ProRes 视频编码工作流调用 macOS 自带的 VideoToolbox 硬件能力，正常工作流禁止软件视频编码回退。这仅表示使用设备已有能力，不代表本项目向用户授予任何额外编解码专利权利、商标许可或 Apple ProRes 产品授权。用户需自行确保其具体用途具有适用的权利；本声明不排除、限制或转嫁发行方依法应履行的义务。完整公开二进制分发授权尚未确认，当前源码发布不含安装包或编解码器二进制。

Shrinkroom's H.264, HEVC (H.265), and ProRes video encoding workflows call the macOS-provided VideoToolbox hardware capabilities, with software video encoding fallback disabled. This uses existing device capabilities and grants no additional codec patent rights, trademark permissions, or Apple ProRes product authorization. Users must ensure their intended use is appropriately authorized; this notice does not exclude, limit, or shift any legal obligations of the distributor. Full public binary distribution clearance is not yet confirmed; the source-only repository contains no installer or codec binaries.

### Qualified candidate FFmpeg capability inventory / 本机候选 FFmpeg 能力清单

The separately staged FFmpeg 9.0.2 binary (SHA-256 `2572a37984e002ae9263a3457c8065b227eddd3352b01941722cf980629a0d64`) was inspected with `-encoders`, `-decoders`, and `-buildconf`; that binary is **not** in this source repository. Build flags include `--disable-gpl --disable-nonfree --disable-autodetect --disable-network --enable-videotoolbox --enable-audiotoolbox --enable-static --disable-shared --disable-encoder=prores,prores_aw,prores_ks,aac`. These flags are not a patent-clearance determination.

| Codec | Encoders present in qualified binary<br>候选二进制含有的编码器 | Decoders present<br>含有的解码器 |
|---|---|---|
| H.264 | `h264_videotoolbox` only; no native software H.264 encoder<br>仅硬件 | `h264` native software |
| HEVC | `hevc_videotoolbox` only; no native software HEVC encoder<br>仅硬件 | `hevc` native software |
| ProRes | `prores_videotoolbox` only; native `prores`, `prores_aw`, `prores_ks` disabled | native `prores`, `prores_raw` |
| AAC | system `aac_at`; native software `aac` disabled | native `aac`, `aac_fixed`, `aac_latm`; system `aac_at` |

Actual application behavior: video output uses the explicit VideoToolbox encoder with `-allow_sw 0`, including OSV and supported RAW export paths. Ordinary audio tracks are copied, not re-encoded; the four unselected native software ProRes and AAC encoders are disabled in the reduced build. All 491 decoder entries are unchanged compared with the preceding candidate. Native software decoding can be used for input processing and technical decode checks. The bundled build therefore cannot be accurately represented as containing *only* macOS system codecs or as free of software codec distribution considerations. Synthetic verification passed H.264, HEVC Main10, ProRes LT hardware output and decoding, exact AAC packet-copy preservation (48 packets each), and dual HEVC Main10 encoding. No supported application workflow was intentionally removed; native software decoders and third-party patent/product authorization remain binary release considerations. These checks are not legal authorization.

实际应用：视频输出明确指定 VideoToolbox 且 `-allow_sw 0`（含 OSV 和已实现的 RAW 导出）。普通流程复制原音轨；精简构建已移除正常工作流没有选用的四个软件 ProRes/AAC 编码器，原 491 项解码器清单不变。输入处理和技术解码检查可能调用 FFmpeg 原生软件解码器。不能把候选二进制描述为「只有系统编解码器」或据此宣称免专利/分发义务。合成验证已通过 H.264、HEVC Main10、ProRes LT 硬件编码和解码、每次 48 个 AAC 包及时间戳 SHA 一致、双路 HEVC Main10 硬编；不等于公开分发权利。未有意删除应用支持的工作流。完整公开二进制授权须另行判断。

Remaining unresolved: actual jurisdictions and scope of software H.264, HEVC, ProRes/ProRes RAW and AAC decoder/patent/product rights, separate from LGPL/MIT copyright compliance. Apple VideoToolbox API is intended for app developers; it does not authorize redistribution of separate software codec implementations. Apple Developer ID/notarization are intentionally not obtained for this local preview, and are separate from the codec-rights question. See https://developer.apple.com/videos/play/wwdc2020/10090/, https://accessadvance.com/faq/, and https://www.via-la.com/licensing-programs/avc-h-264/. No full public binary clearance is claimed.

尚未解决：实际司法辖区与原生软件 H.264、HEVC、ProRes/ProRes RAW、AAC 解码器专利或产品授权的适用范围，与 LGPL/MIT 著作权合规独立。Apple 面向应用开发者的 VideoToolbox API 不代表批准分发独立的软件编解码器实现。本机预览按用户选择未申请 Developer ID 签名或公证，与编解码权利问题独立。未宣称完整公开二进制清权。
