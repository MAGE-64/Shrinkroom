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

> Pre-1.0 development preview, source-only. Public binary distribution and codec rights review are pending; no installer or runtime binary is published here.
>
> 1.0 之前的开发预览，仅发布源码；安装包与编解码权利仍待核实，此仓库未发布安装器或运行时二进制。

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
0.7.4 build target: Apple Silicon (arm64) macOS 27.0+. See PORTABLE-BUILD.md for exact dependency versions, provenance and build steps; the qualified runtime tree is provided separately as a release asset after clearance. Unpack it into runtime/ and run `zsh ./build-release-ready.sh` using Apple's Xcode command-line tools and the supported SDK. Included tests use synthetic fixtures only. The app was verified on the developer's M1 Pro with a renamed/moved bundle and an isolated HOME/PATH, 80 Mach-O dependencies confined to bundle/system, real qualified Sony and OSV samples, and an actual update settings panel. Other OS/hardware combinations are not claimed.

0.7.4 构建目标为 Apple Silicon Mac（arm64）macOS 27.0 及更高版本。`PORTABLE-BUILD.md` 记录依赖、来源及构建方式；正式发行获准后另行提供合格运行时。开发机 M1 Pro 已实测移位应用、隔离 HOME 和 PATH、80 个 Mach-O 依赖闭包、合格 Sony 与 OSV 样片及更新设置面板。不宣称其他系统或硬件已支持。

## Privacy and safety
Local processing. No source material or media logs are sent to GitHub by the update checker. Internet access is used only for explicitly enabled/manually requested update checks and user-requested downloads. Originals are not silently replaced or deleted; generated output deletion is scoped; separate undo/retirement and verification rules apply.

素材在本机处理；更新检查不向 GitHub 发送源素材或媒体日志。联网仅用于明确启用或手动触发的更新检查和用户请求的下载。原片不会被静默替换或删除；成品删除限定范围，回退、清退及核验遵守独立规则。
 
## Licenses and notices
See THIRD_PARTY_NOTICES.txt and corresponding source archives. The bundled independent FFmpeg tools are LGPL 2.1-or-later; applicable corresponding source must remain available with the downloadable package. Other components retain their own licenses. Project-owned source and documentation: MIT (Copyright (c) 2027 MAGE-64), see `LICENSE`. Third-party licenses remain separate. The MIT license is not a third-party codec patent or product authorization. The preview is not Apple Developer ID signed or notarized; macOS may reject an untrusted download. No instructions to bypass Gatekeeper are provided. The clean source and build instructions are available as source-only documentation.

自有源码采用 MIT（2027 MAGE-64）；第三方与专利、产品授权独立。独立 FFmpeg 工具遵循 LGPL 2.1 或更高版本；正式提供安装包时需附对应源码及许可。候选安装包并未取得 Developer ID 签名或苹果公证，macOS 可能拒绝运行，不提供绕过安全机制的指引。

## 编解码许可声明 / Codec licensing notice

缩印室的 H.264、HEVC（H.265）和 ProRes 视频编码工作流调用 macOS 自带的 VideoToolbox 硬件能力，正常工作流禁止软件视频编码回退。这仅表示使用设备已有能力，不代表本项目向用户授予任何额外编解码专利权利、商标许可或 Apple ProRes 产品授权。用户需自行确保其具体用途具有适用的权利；本声明不排除、限制或转嫁发行方依法应履行的义务。完整公开二进制分发授权尚未确认，当前源码发布不含安装包或编解码器二进制。

Shrinkroom's H.264, HEVC (H.265), and ProRes video encoding workflows call the macOS-provided VideoToolbox hardware capabilities, with software video encoding fallback disabled. This uses existing device capabilities and grants no additional codec patent rights, trademark permissions, or Apple ProRes product authorization. Users must ensure their intended use is appropriately authorized; this notice does not exclude, limit, or shift any legal obligations of the distributor. Full public binary distribution clearance is not yet confirmed; the source-only repository contains no installer or codec binaries.

## 安装与安全 / Installation & security

获准正式发行后，主要下载 `Shrinkroom-0.7.4-macOS-arm64.dmg`，先核 SHA-256，再双击挂载，通过正常 macOS 安全检查后将应用拖至 Applications。ZIP 仅为备选；依赖已随应用内置。

After distribution clearance, the primary download is the macOS arm64 DMG; verify its SHA-256, mount it, and drag the app to Applications using the normal system security workflow. ZIP is optional. First launch follows the first macOS preferred language (Chinese variants → Simplified Chinese, others → English); an existing manual language choice is retained.

本项目采用 GitHub 直接分发（侧载）路线。预览包未获得 Developer ID 签名或苹果公证，由用户自主选择下载及安装；macOS 安全判断不改变，可能拒绝运行。另见 `INSTALL.md` 的完整声明。

The planned preview distribution is via GitHub, outside the Mac App Store; it is locally ad-hoc signed, not Developer ID signed or notarized. Users retain the normal OS security checks and choose whether to install. See `INSTALL.md` for details.

## Contribute / 反馈
Report the software version, system architecture, reproducible steps and sanitized diagnostics only. Never attach private footage, file paths, tokens or full personal logs.

反馈请提供版本、系统架构、复现步骤及已脱敏诊断；不要附私密素材、个人路径、令牌或全量个人日志。
