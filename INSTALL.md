# Shrinkroom for Mac · 安装与安全 / Installation and security

> **Shrinkroom for Mac**  
> **缩印室 Mac 版**
>
> Apple Silicon macOS 15.0+ build target (arm64). Tested on M1 Pro macOS 27.3; macOS 15 runtime verification pending. Windows is not supported; there is no Windows version or workaround. Intel Mac and older macOS are not supported by this build.
>
> 仅支持 Apple Silicon 芯片的 Mac（最低构建目标 macOS 15.0，15实机验收待完成）；当前完全不支持 Windows，也不提供 Windows 版本或替代安装方法。Intel Mac 与更早 macOS 不受此构建支持。

## Platform compatibility / 平台兼容

| Platform<br>平台 | Status<br>状态 |
|---|---|
| Apple Silicon Mac (arm64), macOS 15.0+ | Build target; tested on M1 Pro macOS 27.3; macOS 15 runtime pending<br>构建目标15.0；27.3实测，15实机待验 |
| Intel Mac (x86_64) | Not supported<br>不支持 |
| macOS below 15.0 | Not qualified for this release<br>本版不支持 |
| Windows (all architectures) | **Not supported**<br>**完全不支持** |
| Linux, Android, iOS | Not supported<br>不支持 |

> 官方源码仓库  
> Official source repository: https://github.com/MAGE-64/Shrinkroom

> 适用于 0.7.10 GitHub 免费发行包。
> Applies to the 0.7.10 GitHub release.
 
## 关于直接安装（侧载）
缩印室的 GitHub 发行包通过 Mac App Store 之外的渠道分发，由用户自行选择下载、验证及安装。此版本使用本地 ad-hoc 签名做完整性校验，**没有 Apple Developer ID 签名、未经过苹果公证、未获得苹果对该安装包的认证**。这不是 Apple 对安装或任何编解码专利作出的许可。macOS Gatekeeper 和系统安全判断保持原样；不同系统版本及下载来源可能显示警告或拒绝启动。本项目不要求关闭 Gatekeeper、修改安全策略、签入管理员密码、执行来历不明脚本或绕过系统提示。无法正常通过系统检查时，可选择暂不安装，或者在公开源码可用后自己审阅、构建。

## 下载后的检查（适用 0.7.10 正式发布）

优先下载 `Shrinkroom-0.7.10-macOS-arm64.dmg`，核对 `SHA256SUMS.txt`。双击挂载只读磁盘映像，将应用复制到 Mac 的 Applications 文件夹后弹出磁盘映像；也可复制到自己允许的位置。不要求安装其他运行依赖。

Preferred package: verify SHA-256, mount DMG, drag app to Applications and eject the disk image. Do not bypass Gatekeeper.

仅使用本项目经过核准的 GitHub Release 页面。核对适用版本、Apple Silicon 架构、SHA256SUMS 中对应文件的摘要和发布说明；通过自身系统安全检查后，再由用户选择将应用放入应用程序目录或其他适合位置。更新检查默认关闭，开启后只自动检查有合格 arm64 DMG 的版本；源码或仅 ZIP 的发布不触发安装更新。下载需用户主动选择，程序不会静默执行或覆盖安装包。不要信任非官方第三方重新打包的版本。

## English
The GitHub release is for Apple Silicon Macs only, distributed outside the Mac App Store. Windows is not supported. Users decide whether to download, inspect, and install it. The package is locally ad-hoc signed for integrity; it is **not Developer ID signed, not notarized by Apple, and not Apple-certified**. Direct distribution is not an Apple license or a codec patent license. macOS Gatekeeper and the user's security settings remain intact, and the operating system may refuse to launch an unnotarized download. We do not recommend disabling security protections, bypassing warnings, running untrusted scripts, or granting administrative privileges to the preview. If blocked, decline installation or review and build the published source when available. Obtain the package only from the approved GitHub Release, verify its version, architecture and SHA-256, and use the system's normal installation and security workflow. Automatic update checking is opt-in and recognizes only releases with a qualified arm64 DMG; source-only and ZIP-only releases are ignored. Downloads are explicitly user-initiated, not silently executed.

## 编解码许可声明 / Codec licensing notice

0.7.5 对 H.264、HEVC、ProRes、ProRes RAW 与 AAC 的已验证输入采用 macOS 自带的 AVFoundation、VideoToolbox 或 AudioToolbox 系统解码；系统可能选择软件解码。输出视频仅使用 VideoToolbox 硬件编码，不允许软件编码回退。随包 FFmpeg 已移除七项原生解码器及其依赖 IMM5，仍包含 483 项其他解码器与码流解析器。项目不提供任何额外专利、商标或 Apple ProRes 产品授权；用户应确保适用使用权利，并不排除或转嫁发行方依法承担的义务。系统接口迁移降低部分独立实现分发风险，但不是完整专利或产品授权认定。

Version 0.7.5 uses macOS-provided AVFoundation, VideoToolbox or AudioToolbox decoding for qualified H.264, HEVC, ProRes, ProRes RAW and AAC inputs; the operating system may decode in software. Video output requires VideoToolbox hardware encoding, with no software encoding fallback. Bundled FFmpeg removes seven native decoders and dependent IMM5, but retains 483 other decoder entries and bitstream parsers. The project grants no additional patents, trademark rights or Apple ProRes product authorization. Users must ensure appropriate rights for their use; this does not exclude or shift the distributor’s legal obligations. Migration to system APIs reduces some standalone implementation distribution risk, but does not constitute comprehensive patent or product clearance.

## 其他许可 / Other licenses
安装包签名、公证、第三方代码许可证、视频专利及 Apple ProRes 产品授权是独立事项；请参见第三方组件说明。未公证不等于免专利或第三方软件许可证。

自有源码 MIT（2027 MAGE-64）仅授予自有作品版权许可，不改变第三方组件或编解码产品或专利权利。

Project-owned source MIT license does not grant third-party codec patents, product authorizations, or proprietary application rights.


## 0.7.6 public updates

Public update checks now use the fixed GitHub release website and release assets, not the unauthenticated REST API. No login or token is required; only exact stable SemVer tags, exact arm64 DMG names, an unambiguous SHA-256 entry and verified bounded asset lengths qualify. The user initiates downloads and manually installs after verification. Private repository authorization remains optional and uses the previous authenticated REST flow; its prerelease switch only applies to private access. This does not bypass website restrictions or normal macOS security checks.

公开检查更新改用固定 GitHub 发布网页及资产，不使用匿名 REST API。无需登录或令牌；仅接受严格稳定版本号、精确 arm64 DMG 文件名、唯一 SHA-256 摘要和经过核验的有界资产长度。下载由用户主动触发，校验后手动安装；私有仓库认证为可选，沿用已授权 REST 流程，预发布选项只适用于私库。不绕过网页限制或 macOS 安全检查。
