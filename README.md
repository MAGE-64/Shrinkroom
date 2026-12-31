# Shrinkroom for Mac · 缩印室 Mac 版

> **Shrinkroom for Mac · 缩印室 Mac 版**
> Apple Silicon macOS 27.0+ only (arm64). Windows is not supported; there is no Windows version or workaround. Intel Mac and older macOS are not supported by this build.
> 仅支持 Apple Silicon 芯片的 Mac（macOS 27.0 或更高版本）；当前完全不支持 Windows，也不提供 Windows 版本或替代安装方法。Intel Mac 与更早 macOS 不受此构建支持。

A local-first Apple silicon macOS video archiving workspace, designed for field editing and preserving the information needed for later post-production. / 一款面向多设备旅拍素材的本地影像归档工具。
 
> 官方源码仓库 / Official source repository: https://github.com/MAGE-64/Shrinkroom

> Pre-1.0 development preview. Public release approval and codec rights review are pending; do not distribute this draft as a release.

## Scope / 功能
- Multiple media queues; source-adjacent or per-queue output, explicit encoding settings.
- Apple VideoToolbox hardware encoding only; no software video encoding fallback. Real capability detection.
- Preserve source H.264/H.265 by default; optional explicit format policy. Selected supported OSV native repack and companion-file preservation.
- Review outputs and compare to originals before any archival action; RAW export is independent and never substitutes for original RAW.
- CLI and scoped local MCP access; directory watch remains CLI-only.
- The local app bundles its required redistributable runtime dependencies. Selected RAW workflows require an already installed, properly licensed DaVinci Resolve; no Resolve codecs or application are included.
- Update checking is opt-in; checks occur on launch, at most once per day. Private release access requires a user-authorized read-only token stored only in the macOS Keychain. Downloads are user-initiated and SHA-256 verified; no silent installation or weakening of system security.

## Platform compatibility / 平台兼容

| Platform / 平台 | Status / 状态 |
|---|---|
| Apple Silicon Mac (arm64), macOS 27.0+ | Supported build / 本版支持；已在 M1 Pro 实测 |
| Intel Mac (x86_64) | Not supported / 不支持 |
| macOS below 27.0 | Not supported by this build / 本版不支持 |
| Windows (all architectures) | **Not supported / 完全不支持** |
| Linux, Android, iOS | Not supported / 不支持 |

## Build and compatibility
0.7.4 build target: Apple Silicon (arm64) macOS 27.0+. See PORTABLE-BUILD.md for exact dependency versions, provenance and build steps; the qualified runtime tree is provided separately as a release asset after clearance. Unpack it into runtime/ and run build-release-ready.sh using Apple's Xcode command-line tools and the supported SDK. Included tests use synthetic fixtures only. The app was verified on the developer's M1 Pro with a renamed/moved bundle and an isolated HOME/PATH, 80 Mach-O dependencies confined to bundle/system, real qualified Sony and OSV samples, and an actual update settings panel. Other OS/hardware combinations are not claimed.

## Privacy and safety
Local processing. No source material or media logs are sent to GitHub by the update checker. Internet access is used only for explicitly enabled/manually requested update checks and user-requested downloads. Originals are not silently replaced or deleted; generated output deletion is scoped; separate undo/retirement and verification rules apply.
 
## Licenses and notices
See THIRD_PARTY_NOTICES.txt and corresponding source archives. The bundled independent FFmpeg tools are LGPL 2.1-or-later; applicable corresponding source must remain available with the downloadable package. Other components retain their own licenses. Project-owned source and documentation: MIT (Copyright (c) 2027 MAGE-64), see `LICENSE`. Third-party licenses remain separate. The MIT license is not a third-party codec patent or product authorization. / 自有源码采用 MIT；第三方与专利、产品授权独立。 The preview is not Apple Developer ID signed or notarized; macOS may reject an untrusted download. No instructions to bypass Gatekeeper are provided. The clean source and build instructions are an alternative once release permission is confirmed.

## 安装与安全 / Installation & security

获准正式发行后，主要下载 `Shrinkroom-0.7.4-macOS-arm64.dmg`，先核 SHA-256，再双击挂载，通过正常 macOS 安全检查后将应用拖至 Applications。ZIP 仅为备选；依赖已随应用内置。/ After distribution clearance, the primary download is the macOS arm64 DMG; verify its SHA-256, mount it, and drag the app to Applications using the normal system security workflow. ZIP is optional. First launch follows the first macOS preferred language (Chinese variants → Simplified Chinese, others → English); an existing manual language choice is retained.
本项目采用 GitHub 直接分发（侧载）路线。预览包未获得 Developer ID 签名或苹果公证，由用户自主选择下载及安装；macOS 安全判断不改变，可能拒绝运行。另见 `INSTALL.md` 的完整声明。
The planned preview distribution is via GitHub, outside the Mac App Store; it is locally ad-hoc signed, not Developer ID signed or notarized. Users retain the normal OS security checks and choose whether to install. See `INSTALL.md` for details.

## Contribute / 反馈
Report the software version, system architecture, reproducible steps and sanitized diagnostics only. Never attach private footage, file paths, tokens or full personal logs.
