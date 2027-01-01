# License scope / 许可范围

Project-owned source and documentation: MIT, Copyright (c) 2027 MAGE-64. See LICENSE. All third-party components retain their own copyrights and licenses.

本项目自有源码及文档采用 MIT，版权人为 2027 MAGE-64。第三方组件保留各自著作权和许可。

## 编解码许可声明 / Codec licensing notice

0.7.5 对 H.264、HEVC、ProRes、ProRes RAW 与 AAC 的已验证输入采用 macOS 自带的 AVFoundation、VideoToolbox 或 AudioToolbox 系统解码；系统可能选择软件解码。输出视频仅使用 VideoToolbox 硬件编码，不允许软件编码回退。随包 FFmpeg 已移除七项原生解码器及其依赖 IMM5，仍包含 483 项其他解码器与码流解析器。项目不提供任何额外专利、商标或 Apple ProRes 产品授权；用户应确保适用使用权利，并不排除或转嫁发行方依法承担的义务。系统接口迁移降低部分独立实现分发风险，但不是完整专利或产品授权认定。

Version 0.7.5 uses macOS-provided AVFoundation, VideoToolbox or AudioToolbox decoding for qualified H.264, HEVC, ProRes, ProRes RAW and AAC inputs; the operating system may decode in software. Video output requires VideoToolbox hardware encoding, with no software encoding fallback. Bundled FFmpeg removes seven native decoders and dependent IMM5, but retains 483 other decoder entries and bitstream parsers. The project grants no additional patents, trademark rights or Apple ProRes product authorization. Users must ensure appropriate rights for their use; this does not exclude or shift the distributor’s legal obligations. Migration to system APIs reduces some standalone implementation distribution risk, but does not constitute comprehensive patent or product clearance.

## Exact distributed codec scope

FFmpeg/FFprobe 9.0.2, LGPL-2.1-or-later; independent subprocesses, not linked into the application. The exact configuration, unmodified corresponding source, build recipe and full license are included in the application and the release source asset. Native software encoders prores, prores_aw, prores_ks and aac are disabled. Native decoders h264, hevc, prores, prores_raw, aac, aac_fixed and aac_latm are disabled; IMM5 is removed by their dependency closure. System aac_at remains. H.264, HEVC, ProRes and AAC bitstream parsers remain. Other FFmpeg codec implementations are retained for existing workflows. See the actual inventory accompanying this release. The inventory and LGPL compliance are not a legal determination of patent, trademark or proprietary product authorization. Apple macOS frameworks and externally installed Resolve are not redistributed. No Apple Developer ID or notarization is claimed. See the corresponding source and LICENSE files, https://ffmpeg.org/legal.html, https://developer.apple.com/documentation/videotoolbox, https://accessadvance.com/faq/, and https://www.via-la.com/licensing-programs/avc-h-264/.

本版 FFmpeg 与 FFprobe 9.0.2 为独立进程，遵循 LGPL-2.1 或更高版本；完整对应源码、构建配方、配置及许可证随包与发布源码资产提供。禁用四项原生软件编码器及七项原生软件解码器和依赖 IMM5；保留系统 aac_at、相关码流解析器及其他现有格式所需实现。实际清单随发行提供；开源版权合规与专利、商标、专有产品授权是独立事项。不会分发苹果系统框架或达芬奇。没有 Developer ID 签名或苹果公证。

0.7.6 changes the public update transport only; the third-party runtime, codec inventory and legal scope are unchanged from 0.7.5.

0.7.6 只改变公开更新传输方式；第三方运行时、编解码器清单和权利边界与 0.7.5 一致。
