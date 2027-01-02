# Shrinkroom for Mac · 缩印室 Mac 版

> **Shrinkroom for Mac**  
> **缩印室 Mac 版**
>
> Apple Silicon macOS 27.0+ only (arm64). Windows is not supported; there is no Windows version or workaround. Intel Mac and older macOS are not supported by this build.
>
> 仅支持 Apple Silicon 芯片的 Mac（macOS 27.0 或更高版本）；当前完全不支持 Windows，也不提供 Windows 版本或替代安装方法。Intel Mac 与更早 macOS 不受此构建支持。

A local-first Apple silicon macOS video archiving workspace, designed for field editing and preserving the information needed for later post-production.

一款面向多设备旅拍素材的本地影像归档工具。

> 官方源码仓库  
> Official source repository: https://github.com/MAGE-64/Shrinkroom

> Pre-1.0 stable release; installer and corresponding third-party source are available through GitHub Releases.
>
> 1.0 之前的开发正式版本；安装器及对应第三方源码通过 GitHub Releases 下载。

## Scope / 功能
- 支持多素材队列、原目录旁或逐队列输出及明确的编码参数。  
  Multiple media queues; source-adjacent or per-queue output, explicit encoding settings.
- 输出视频仅调用 Apple VideoToolbox 硬件编码，禁止软件视频编码回退；根据本机实测检测能力。  
  Apple VideoToolbox hardware encoding only; no software video encoding fallback. Real capability detection.
- 默认保持源 H.264 或 H.265 编码，可显式选择统一格式。支持经验证的 OSV 原生回封及附属文件保留。  
  Preserve source H.264/H.265 by default; optional explicit format policy. Selected supported OSV native repack and companion-file preservation.
- 归档前检查并比较原片与成品；RAW 独立导出，不替换原始 RAW。  
  Review outputs and compare to originals before any archival action; RAW export is independent and never substitutes for original RAW.
- 支持 CLI 及限定目录本地 MCP；监控目录仅在 CLI 中提供。  
  CLI and scoped local MCP access; directory watch remains CLI-only.
- 本机候选内置必需运行依赖。部分 RAW 流程要求用户另行合法安装 DaVinci Resolve，不复制达芬奇及其专有编解码器。  
  The local app bundles its required redistributable runtime dependencies. Selected RAW workflows require an already installed, properly licensed DaVinci Resolve; no Resolve codecs or application are included.
- 更新检查默认关闭；启用后启动时每日最多检查一次。私库访问需要用户自行授权只读令牌，并仅存入 macOS 钥匙串。仅将有合格 arm64 DMG 的版本识别为可安装更新；源码或仅 ZIP 的发布不触发安装更新。下载由用户主动发起且核对 SHA-256，不静默安装或削弱系统安全。  
  Update checking is opt-in; checks occur on launch, at most once per day. Private release access requires a user-authorized read-only token stored only in the macOS Keychain. Only a release with a qualified arm64 DMG is an installable update; source-only or ZIP-only releases are ignored. Downloads are user-initiated and SHA-256 verified; no silent installation or weakening of system security.

## Platform compatibility / 平台兼容

| Platform<br>平台 | Status<br>状态 |
|---|---|
| Apple Silicon Mac (arm64), macOS 27.0+ | Supported build<br>本版支持；已在 M1 Pro 实测 |
| Intel Mac (x86_64) | Not supported<br>不支持 |
| macOS below 27.0 | Not supported by this build<br>本版不支持 |
| Windows (all architectures) | **Not supported**<br>**完全不支持** |
| Linux, Android, iOS | Not supported<br>不支持 |

## Build and compatibility
0.7.7 build target: Apple Silicon (arm64) macOS 27.0+. See PORTABLE-BUILD.md for exact dependency versions, provenance and build steps; the runtime tree is included in the DMG. Copy the runtime subdirectories from its Resources into runtime/ and run `zsh ./build-release-ready.sh` using Apple's Xcode command-line tools and the supported SDK. Included tests use synthetic fixtures only. The unchanged 0.7.5 media pipeline was verified on the developer's M1 Pro; 0.7.6 retests the public updater. The app was previously verified with a renamed/moved bundle and an isolated HOME/PATH, 82 Mach-O dependencies confined to bundle/system, real qualified Sony and OSV samples, and an actual update settings panel. Other OS/hardware combinations are not claimed.

0.7.7 构建目标为 Apple Silicon Mac（arm64）macOS 27.0 及更高版本。`PORTABLE-BUILD.md` 记录依赖、来源及构建方式；运行时内置在 DMG 中，可从应用 Resources 复制相应目录至 runtime/。未改变的 0.7.5 媒体链路已在 M1 Pro 实测；0.7.6 直接重测公开更新。此前已实测移位应用、隔离 HOME 和 PATH、82 个 Mach-O 依赖闭包、合格 Sony 与 OSV 样片及更新设置面板。不宣称其他系统或硬件已支持。

## Privacy and safety
Local processing. No source material or media logs are sent to GitHub by the update checker. Internet access is used only for explicitly enabled/manually requested update checks and user-requested downloads. Originals are not silently replaced or deleted; generated output deletion is scoped; separate undo/retirement and verification rules apply.

素材在本机处理；更新检查不向 GitHub 发送源素材或媒体日志。联网仅用于明确启用或手动触发的更新检查和用户请求的下载。原片不会被静默替换或删除；成品删除限定范围，回退、清退及核验遵守独立规则。
 
## Licenses and notices
See THIRD_PARTY_NOTICES.txt and corresponding source archives. The bundled independent FFmpeg tools are LGPL 2.1-or-later; applicable corresponding source must remain available with the downloadable package. Other components retain their own licenses. Project-owned source and documentation: MIT (Copyright (c) 2027 MAGE-64), see `LICENSE`. Third-party licenses remain separate. The MIT license is not a third-party codec patent or product authorization. The release is not Apple Developer ID signed or notarized; macOS may reject an untrusted download. No instructions to bypass Gatekeeper are provided. The clean source and build instructions are available as source-only documentation.

自有源码采用 MIT（2027 MAGE-64）；第三方与专利、产品授权独立。独立 FFmpeg 工具遵循 LGPL 2.1 或更高版本；安装包与对应源码及许可一同提供。安装包并未取得 Developer ID 签名或苹果公证，macOS 可能拒绝运行，不提供绕过安全机制的指引。

## 编解码许可声明 / Codec licensing notice

0.7.5 对 H.264、HEVC、ProRes、ProRes RAW 与 AAC 的已验证输入采用 macOS 自带的 AVFoundation、VideoToolbox 或 AudioToolbox 系统解码；系统可能选择软件解码。输出视频仅使用 VideoToolbox 硬件编码，不允许软件编码回退。随包 FFmpeg 已移除七项原生解码器及其依赖 IMM5，仍包含 483 项其他解码器与码流解析器。项目不提供任何额外专利、商标或 Apple ProRes 产品授权；用户应确保适用使用权利，并不排除或转嫁发行方依法承担的义务。系统接口迁移降低部分独立实现分发风险，但不是完整专利或产品授权认定。

Version 0.7.5 uses macOS-provided AVFoundation, VideoToolbox or AudioToolbox decoding for qualified H.264, HEVC, ProRes, ProRes RAW and AAC inputs; the operating system may decode in software. Video output requires VideoToolbox hardware encoding, with no software encoding fallback. Bundled FFmpeg removes seven native decoders and dependent IMM5, but retains 483 other decoder entries and bitstream parsers. The project grants no additional patents, trademark rights or Apple ProRes product authorization. Users must ensure appropriate rights for their use; this does not exclude or shift the distributor’s legal obligations. Migration to system APIs reduces some standalone implementation distribution risk, but does not constitute comprehensive patent or product clearance.

## 安装与安全 / Installation & security

主要下载 `Shrinkroom-0.7.7-macOS-arm64.dmg`，先核 SHA-256，再双击挂载，通过正常 macOS 安全检查后将应用拖至 Applications。依赖已随应用内置。

The primary download is the macOS arm64 DMG; verify its SHA-256, mount it, and drag the app to Applications using the normal system security workflow. First launch follows the first macOS preferred language (Chinese variants → Simplified Chinese, others → English); an existing manual language choice is retained.

本项目采用 GitHub 直接分发（侧载）路线。预览包未获得 Developer ID 签名或苹果公证，由用户自主选择下载及安装；macOS 安全判断不改变，可能拒绝运行。另见 `INSTALL.md` 的完整声明。

Distribution is via GitHub, outside the Mac App Store; it is locally ad-hoc signed, not Developer ID signed or notarized. Users retain the normal OS security checks and choose whether to install. See `INSTALL.md` for details.

## Contribute / 反馈
Report the software version, system architecture, reproducible steps and sanitized diagnostics only. Never attach private footage, file paths, tokens or full personal logs.

反馈请提供版本、系统架构、复现步骤及已脱敏诊断；不要附私密素材、个人路径、令牌或全量个人日志。

## 0.7.5 compatibility details

Qualified inputs and outputs include ordinary H.264/HEVC/ProRes 422, Sony XAVC with private metadata, dual-lens OSV with LRF, and supported RAW export. Custom resolution and rational frame rates are available only for ordinary unprotected timelines. Tests covered synthetic 23.976/25/59.94 fps and 10-bit 4:2:2 output. Real Canon CRM, Sony OCN, Sony XAVC and OSV were tested on M1 Pro. Earlier Ronin ProRes RAW native development remains supported by the same system path; a full Ronin re-encode was not repeated in 0.7.5. IMM5 AVI is not supported; ProRes 4444 and mid-stream format changes are unqualified. Unsupported inputs fail explicitly; the original is preserved.

已验证普通 H.264、HEVC、ProRes 422，带私有元数据的 Sony XAVC、双路 OSV 与 LRF，以及适用的 RAW 独立导出。自定义分辨率和有理数帧率仅适用于无保护时间轴的普通素材。合成测试覆盖 23.976、25、59.94 fps 及 10-bit 4:2:2 输出；M1 Pro 实测 Canon CRM、Sony OCN、Sony XAVC、OSV。Ronin ProRes RAW 沿用此前验证的系统显影路径，未重复 0.7.5 全片编码。IMM5 AVI 不支持，ProRes 4444 与中途格式变化未获验证。遇到不支持内容明确停止并保留原片。


## 0.7.6 public updates

Public update checks now use the fixed GitHub release website and release assets, not the unauthenticated REST API. No login or token is required; only exact stable SemVer tags, exact arm64 DMG names, an unambiguous SHA-256 entry and verified bounded asset lengths qualify. The user initiates downloads and manually installs after verification. Private repository authorization remains optional and uses the previous authenticated REST flow; its prerelease switch only applies to private access. This does not bypass website restrictions or normal macOS security checks.

公开检查更新改用固定 GitHub 发布网页及资产，不使用匿名 REST API。无需登录或令牌；仅接受严格稳定版本号、精确 arm64 DMG 文件名、唯一 SHA-256 摘要和经过核验的有界资产长度。下载由用户主动触发，校验后手动安装；私有仓库认证为可选，沿用已授权 REST 流程，预发布选项只适用于私库。不绕过网页限制或 macOS 安全检查。

## 0.7.7 · AVC 10-bit 4:2:2 policy / H.264 10-bit 4:2:2 覆盖规则

For qualified ordinary AVC `yuv422p10le` (including Canon and qualified Sony XAVC/RTMD), Preserve and All HEVC both use hardware HEVC `yuv422p10le` without reducing bit depth or chroma. All H.264 conflicts fail before rendering; other existing source policies, safety gates, qualified geometry/timecode, color, audio and private tracks remain unchanged. System decoding and hardware-only VideoToolbox output are unchanged. 0.7.7 reuses the validated 0.7.6 third-party runtime.

已验证普通 H.264 `yuv422p10le`（包括佳能及符合原有资格的 Sony XAVC/RTMD）：保持源编码或统一 HEVC 均自动采用硬件 HEVC `yuv422p10le`，不降低位深、色度；强制 H.264 则在渲染前拒绝。其他素材原策略和原有低码率、时间码、色彩、音轨、私有元数据等保护门槛不变，仍使用系统解码和 VideoToolbox 硬件编码。0.7.7 复用 0.7.6 已验证第三方运行时。

### Corresponding third-party source / 第三方对应源码

0.7.7 reuses the byte-identical FFmpeg, GPAC, OSV2MKV and Python runtime and license notices from 0.7.6. The unchanged corresponding source/license archive remains available at [Shrinkroom-0.7.6-ThirdParty-Source-and-Licenses.zip](https://github.com/MAGE-64/Shrinkroom/releases/download/v0.7.6/Shrinkroom-0.7.6-ThirdParty-Source-and-Licenses.zip), SHA-256 `d4316874c0b2f61a70d1dc58ab237efbb5ba27371feb14671ab02a6fd67e39c9`. This is the same existing asset, not a newly uploaded 0.7.7 archive. The rights and licensing statements in LICENSE-STATUS.md, PORTABLE-BUILD.md and THIRD_PARTY_NOTICES.txt are unchanged.

0.7.7 的 FFmpeg、GPAC、OSV2MKV、Python 与许可证说明已核对，与 0.7.6 逐文件字节及链接一致；对应源码及许可证继续由上述 0.7.6 同一公开资产提供。SHA-256 如上，不重复上传。权利边界不变。
