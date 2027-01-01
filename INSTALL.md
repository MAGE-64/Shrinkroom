# Shrinkroom for Mac · 安装与安全 / Installation and security

> **Shrinkroom for Mac**  
> **缩印室 Mac 版**
>
> Apple Silicon macOS 27.0+ only (arm64). Windows is not supported; there is no Windows version or workaround. Intel Mac and older macOS are not supported by this build.
>
> 仅支持 Apple Silicon 芯片的 Mac（macOS 27.0 或更高版本）；当前完全不支持 Windows，也不提供 Windows 版本或替代安装方法。Intel Mac 与更早 macOS 不受此构建支持。

## Platform compatibility / 平台兼容

| Platform<br>平台 | Status<br>状态 |
|---|---|
| Apple Silicon Mac (arm64), macOS 27.0+ | Supported build<br>本版支持；已在 M1 Pro 实测 |
| Intel Mac (x86_64) | Not supported<br>不支持 |
| macOS below 27.0 | Not supported by this build<br>本版不支持 |
| Windows (all architectures) | **Not supported**<br>**完全不支持** |
| Linux, Android, iOS | Not supported<br>不支持 |

> 官方源码仓库  
> Official source repository: https://github.com/MAGE-64/Shrinkroom

> 适用于未来获准发布的 GitHub 免费预览包。当前为待审核文档，未公开发行。
 
## 关于直接安装（侧载）
缩印室的 GitHub 预览包计划通过 Mac App Store 之外的渠道分发，由用户自行选择下载、验证及安装。此版本使用本地 ad-hoc 签名做完整性校验，**没有 Apple Developer ID 签名、未经过苹果公证、未获得苹果对该安装包的认证**。这不是 Apple 对安装或任何编解码专利作出的许可。macOS Gatekeeper 和系统安全判断保持原样；不同系统版本及下载来源可能显示警告或拒绝启动。本项目不要求关闭 Gatekeeper、修改安全策略、签入管理员密码、执行来历不明脚本或绕过系统提示。无法正常通过系统检查时，可选择暂不安装，或者在公开源码可用后自己审阅、构建。

## 下载后的检查（适用未来正式发布）

优先下载 `Shrinkroom-0.7.4-macOS-arm64.dmg`，核对 `SHA256SUMS.txt`。双击挂载只读磁盘映像，将应用拖到同一卷上的 Applications 链接后弹出磁盘映像；也可复制到自己允许的位置。ZIP 为备选，不要求安装其他运行依赖。

Preferred package: verify SHA-256, mount DMG, drag app to Applications and eject the disk image; the ZIP is an optional alternative. Do not bypass Gatekeeper.

仅使用本项目经过核准的 GitHub Release 页面。核对适用版本、Apple Silicon 架构、SHA256SUMS 中对应文件的摘要和发布说明；通过自身系统安全检查后，再由用户选择将应用放入应用程序目录或其他适合位置。更新检查默认关闭，开启后只自动检查有合格 arm64 DMG 的版本；源码或仅 ZIP 的发布不触发安装更新。下载需用户主动选择，程序不会静默执行或覆盖安装包。不要信任非官方第三方重新打包的版本。

## English
The planned GitHub preview is for Apple Silicon Macs only, distributed outside the Mac App Store. Windows is not supported. Users decide whether to download, inspect, and install it. The package is locally ad-hoc signed for integrity; it is **not Developer ID signed, not notarized by Apple, and not Apple-certified**. Direct distribution is not an Apple license or a codec patent license. macOS Gatekeeper and the user's security settings remain intact, and the operating system may refuse to launch an unnotarized download. We do not recommend disabling security protections, bypassing warnings, running untrusted scripts, or granting administrative privileges to the preview. If blocked, decline installation or review and build the published source when available. Obtain the package only from the approved GitHub Release, verify its version, architecture and SHA-256, and use the system's normal installation and security workflow. Automatic update checking is opt-in and recognizes only releases with a qualified arm64 DMG; source-only and ZIP-only releases are ignored. Downloads are explicitly user-initiated, not silently executed.

## 编解码许可声明 / Codec licensing notice

缩印室的 H.264、HEVC（H.265）和 ProRes 视频编码工作流调用 macOS 自带的 VideoToolbox 硬件能力，正常工作流禁止软件视频编码回退。这仅表示使用设备已有能力，不代表本项目向用户授予任何额外编解码专利权利、商标许可或 Apple ProRes 产品授权。用户需自行确保其具体用途具有适用的权利；本声明不排除、限制或转嫁发行方依法应履行的义务。完整公开二进制分发授权尚未确认，当前源码发布不含安装包或编解码器二进制。

Shrinkroom's H.264, HEVC (H.265), and ProRes video encoding workflows call the macOS-provided VideoToolbox hardware capabilities, with software video encoding fallback disabled. This uses existing device capabilities and grants no additional codec patent rights, trademark permissions, or Apple ProRes product authorization. Users must ensure their intended use is appropriately authorized; this notice does not exclude, limit, or shift any legal obligations of the distributor. Full public binary distribution clearance is not yet confirmed; the source-only repository contains no installer or codec binaries.

## 其他许可 / Other licenses
安装包签名、公证、第三方代码许可证、视频专利及 Apple ProRes 产品授权是独立事项；请参见第三方组件说明。未公证不等于免专利或第三方软件许可证。

自有源码 MIT（2027 MAGE-64）仅授予自有作品版权许可，不改变第三方组件或编解码产品或专利权利。

Project-owned source MIT license does not grant third-party codec patents, product authorizations, or proprietary application rights.
