# Shrinkroom for Mac · 缩印室 Mac 版

> **Shrinkroom for Mac**  
> **缩印室 Mac 版**
>
> Apple Silicon (arm64), macOS 15.0+ build target. Tested on M1 Pro macOS 27.3; macOS 15 actual end-to-end runtime qualification is pending. Windows is not supported; there is no Windows version or workaround. Intel Mac and older macOS are not supported by this build.
>
> 仅支持 Apple Silicon 芯片的 Mac；最低构建目标 macOS 15.0，目前 M1 Pro/macOS 27.3 实测，macOS 15 全链路实机验收仍待完成；当前完全不支持 Windows，也不提供 Windows 版本或替代安装方法。Intel Mac 与更早 macOS 不受此构建支持。

Shrinkroom is a local Mac media compression and long-term archiving tool for photographers and video creators. It produces candidates from qualified sources while protecting image specifications, timelines, audio and key metadata, with verification, reversible replacement on supported volumes and separately confirmed retirement of originals.

缩印室是一款面向摄影师和视频创作者的 Mac 本地素材压缩与长期归档工具。针对合格素材，在保护画质规格、时间轴、音轨和关键元数据的前提下生成归档候选，帮助长期归档与后期剪辑，提供验收、受支持卷上的可恢复替换及用户确认清退流程。

> 官方源码仓库  
> Official source repository: https://github.com/MAGE-64/Shrinkroom

> Pre-1.0 stable release; installer and corresponding third-party source are available through GitHub Releases.
>
> 1.0 之前的开发正式版本；安装器及对应第三方源码通过 GitHub Releases 下载。

> **Compatibility clarification:** The previous 0.7.8 DMG requires macOS 27.3 because its bundled FFmpeg and GPAC executables/libraries target 27.3. Its tagged installer is unchanged. 0.7.9 through 0.7.11 use the build target explained below.
>
> **兼容说明：** 历史已发行 0.7.8 安装包内置 FFmpeg 与 GPAC 组件最低为 macOS 27.3；该历史安装包未改。0.7.9 至 0.7.11 构建目标见下文。

## 0.7.11 features / 0.7.11 本版功能

- New reference targets: 4K 100/119.88/120 fps at 120 Mbps; 1080p 50/59.94/60 fps at 40 Mbps; 1080p 239.76/240 fps at 120 Mbps. Existing targets, exact source rates and the low-bitrate gate remain. A preset is not a format-support promise.
- 新参考档位：4K 100/119.88/120p 120 Mbps、1080p 50/59.94/60p 40 Mbps、1080p 239.76/240p 120 Mbps。既有档位、源准确帧率、低码率保护不变；预设不等于所有格式均已放行。
- Native Sony HEVC 10-bit 4:2:2: two additional real qualified 4K 100 and 119.88 fps PCM/RTMD samples passed required hardware decode and encode, full technical and three-frame quality checks and isolated bidirectional Resolve relink. Integer 120 fps native Sony and other sample-table structures (including unqualified co64) are not automatically admitted.
- Sony 原生 HEVC 10-bit 4:2:2：新增两条真实合格 4K 100 与119.88p（PCM/RTMD）样片通过强制硬解硬编、技术及三帧画质、隔离 Resolve 双向重连。Sony 整数120p及其他未验样本表结构（包括未合格co64）不自动放行。
- Qualified Canon XFVC AVC 10-bit 4:2:2: real 1920×1080 239.76 fps Long-GOP and High422 Intra with four mono PCM24 audio tracks, tmcd/cndm and opaque CPF, plus a 29.97 fps no-audio sample, passed strict hardware HEVC 10-bit 4:2:2 output, timeline, private metadata and sample checks. Export only. Resolve showed both HFR source and output as 240.0 with the same adapted frame counts and equivalent bidirectional relink on a 59.94 editing timeline; independent container checks retain exact 240000/1001 and actual frames. Native integer 240 fps projects and other Canon layouts are not claimed.
- 合格 Canon XFVC AVC 10-bit 4:2:2：真实1920×1080 239.76p帧间与帧内素材（4路独立PCM24、tmcd/cndm、CPF），以及29.97p无音样片，均通过严格硬解硬编输出HEVC 10-bit 4:2:2、原时间轴/私有元数据和抽帧质量验收；仅独立导出。Resolve 对239.76源/成均显示240.0与相同适配帧数，在59.94编辑时间轴实测双向重连等价；容器独立验证保留240000/1001与实际帧数。不宣称原生整数240p工程或其他Canon结构已通过。
- Canon CPF (Custom Picture file) is an opaque same-directory exact-stem companion. Preserve original name and bytes, independently verify export copy. Never encode or retire CPF separately; ambiguous or orphan CPF stays protected.
- Canon CPF（自定义图像配置）同目录原名精确绑定主片；原名、字节原样保留及独立核验，不单独编码或清退；冲突、孤立 CPF 保留。
- Confirmed intra-frame clips receive a queue warning because ordinary AVC/HEVC re-encoding may produce inter-frame video. The confirmed removal option affects only eligible, not-yet-processed jobs in the current queue; active and completed jobs, other queues and all on-disk media and companions remain untouched.
- 已确认帧内素材会提示普通 AVC/HEVC 重编码可能变为帧间；“移除全部帧内素材”经确认后只移除当前队列尚未处理的已确认项，不影响在途/已完成或其他队列，更不删除磁盘上的主片与伴随文件。
- Real file-picker input, Path Finder drag-and-drop for Sony and Canon HFR, queue removal/cancel and a complete GUI-started Canon 239.76 fps hardware compression passed. Signed Resources remained byte/mode-identical before and after actual CLI/GUI execution with deep strict signature verification. OSV full real recompression and RAW real development were not repeated for this update; their prior qualified paths and runtime remain unchanged.
- 真实GUI添加、Path Finder拖入Sony/Canon高帧率、取消与确认帧内移除、GUI启动Canon239.76真实硬件压缩均通过。实际CLI/GUI运行前后签名资源字节与权限完整不变，严格深层签名通过。本版未重复完整OSV真压及RAW真实显影，其既有资格路径及运行依赖保持不变。

## 0.7.10 established features / 0.7.10 既有功能

Qualified Sony native HEVC export uses required, confirmed VideoToolbox hardware decode and encode (no fallback). Narrow qualification: hvc1/Rext, 3840×2160 50p or 59.94p, full-range 10-bit 4:2:2, video + 48 kHz stereo PCM16be + RTMD, exact qualified Sony atom layout. Preserve or HEVC; forced H.264 and chroma/bit-depth reduction are rejected. Original video timeline, private UUID/RTMD, PCM and accompanying XML copy checks remain protected. Three exact-PTS seek samples enforce the independent sampled quality gate. Export only; other unqualified Sony structures stay HOLD.

合格 Sony 原生 HEVC 新增强制并实测 VideoToolbox 硬解硬编，不回退。当前狭义资格：hvc1/Rext、3840×2160 50p 或 59.94p、全范围 10-bit 4:2:2、视频＋48 kHz 双声道 PCM16be＋RTMD、原有严格 Sony box 结构。保持 HEVC，拒绝强制 H.264 或降低位深色度；原视频时间轴、私有 UUID/RTMD、PCM 及 XML 伴随文件检查保留，三处精确PTS抽帧画质门、仅独立导出。其他未验 Sony 结构继续 HOLD。

Four real native Sony samples (two 50p and two 59.94p) passed full technical checks, three sampled frames and isolated two-way Resolve relink. These samples had no real XML companion; byte-exact companion copy was tested with a synthetic XML fixture. Ordinary H.264/HEVC and real Sony X-OCN export passed the present regression. The OSV/LRF pairing regression passed, and the prior qualified OSV runtime and adapters are unchanged; a complete real OSV recompression was not repeated in 0.7.10.

四条真实原生 Sony 样本（50p 两条、59.94p 两条）通过技术、三帧和隔离 Resolve 双向重连验收。这四条未附真实 XML；以合成 XML 验证逐字节伴随复制。本版通过普通 H.264/HEVC 和真实 Sony X-OCN 导出回归；OSV/LRF 配对回归通过，既有已验 OSV 运行时与适配器不变，但 0.7.10 未重复真实完整 OSV 压缩。

Each processed source directory receives one 缩印记录.json: relative source/output names, identities, real timestamps with timezone, discovered/untreated, skipped/failed, verified candidate, replacement/restore/retirement attempt history. External changes require review; records never authorize media deletion. exFAT supports verified record updates and compatible exports but cannot perform unsupported hardlink/atomic-swap media transactions; the app stops safely before moving originals.

每个实际压缩素材目录自动维护一份《缩印记录.json》：相对源/输出路径、身份、实际时间和时区、已发现未处理、跳过/失败、验收候选、替换恢复清退历史。外部变更待核；记录绝不作为自动删原片授权。exFAT可以进行已验证的记录更新及兼容的独立导出，但不支持硬链接/原子交换的媒体事务会在移动原片前安全拦截。

**OSV output volume:** OSV uses a no-overwrite, hard-link-based output publication step. The tested exFAT volume rejected that primitive (ENOTSUP); OSV export to that output volume therefore stops before encoding. An OSV source on exFAT alone is not the same limitation; choose a supported APFS local output volume. This is separate from the original-replacement transaction constraints. The release did not repeat a full real OSV recompression.

**OSV 输出卷：** OSV 安全发布需要不覆盖的硬链接。实际 exFAT 卷拒绝此操作（ENOTSUP），因此目标输出为该 exFAT 时会在编码前停止；源文件位于 exFAT 并非同一限制，可选择支持的本机 APFS 输出卷。原片原位替换事务限制是另一层保护。本版未重复完整真实 OSV 压缩。

## 0.7.11 Mac 转码规则 / Mac transcode rules

![缩印室 0.7.11 Mac 转码规则](docs/transcode-rules-zh.png)

缩印室 0.7.11 Mac 转码及归档规则。

Shrinkroom 0.7.11 Mac conversion and archival rules.

Created by MAGE64

## 0.7.11 compatibility and release status / 0.7.11 兼容说明

The minimum build target is Apple Silicon macOS 15.0. All 83 arm64 Mach-O entries in the installer have deployment targets no higher than 15.0 (five project components at 15.0, four rebuilt FFmpeg/GPAC components at 14.0, and 74 unchanged Python/OSV components at 11.0). Actual hardware, UI and lightweight media regressions were performed on M1 Pro macOS 27.3. Complete end-to-end execution on a real macOS 15 machine remains unverified. Users testing that OS may report their experience; not every macOS 15 configuration is claimed as qualified.

最低构建目标为 Apple Silicon macOS 15.0；安装包内全部 83 个 arm64 Mach-O 的最低构建目标不高于15.0（5个自有组件15.0，4个重编FFmpeg/GPAC组件14.0，74个未改Python/OSV组件11.0）。实际硬件、界面与轻量媒体回归在M1 Pro/macOS 27.3运行。macOS 15 实机尚未完成完整端到端验收，欢迎实际测试者反馈；不宣称所有 macOS 15 配置已经实测支持。

The rebuilt third-party executables are not binary-identical to 0.7.8. Exact existing corresponding source archives and licenses are unchanged; updated deployment recipes and build configuration are available in [docs/runtime-build](docs/runtime-build). The existing third-party source/notice release asset and SHA are linked below.

本次重编第三方二进制与 0.7.8 不同。对应源代码版本及许可证保持不变；新增部署构建配方及配置见 [docs/runtime-build](docs/runtime-build)。现有第三方对应源码/许可包及SHA见下文。

## Scope / 功能
- 支持多素材队列、原目录旁或逐队列输出及明确的编码参数。  
  Multiple media queues; source-adjacent or per-queue output, explicit encoding settings.
- 输出视频仅调用 Apple VideoToolbox 硬件编码，禁止软件视频编码回退；根据本机实测检测能力。  
  Apple VideoToolbox hardware encoding only; no software video encoding fallback. Real capability detection.
- 默认保持源 H.264 或 H.265 编码，可显式选择统一格式。支持经验证的 OSV 原生回封及附属文件保留。  
  Preserve source H.264/H.265 by default; optional explicit format policy. Selected supported OSV native repack and companion-file preservation.
- 归档前检查并比较原片与成品；RAW 默认独立导出；已单独实证的 Canon CRM / Sony X-OCN 经新归档验收与独立确认可选择替换。<br>
  Review outputs and compare to originals before any archival action; RAW defaults to independent export; qualified Canon CRM and Sony X-OCN may enter separately validated, explicitly confirmed archival replacement.
- 支持 CLI 及限定目录本地 MCP；监控目录仅在 CLI 中提供。  
  CLI and scoped local MCP access; directory watch remains CLI-only.
- 本机候选内置必需运行依赖。部分 RAW 流程要求用户另行合法安装 DaVinci Resolve，不复制达芬奇及其专有编解码器。  
  The local app bundles its required redistributable runtime dependencies. Selected RAW workflows require an already installed, properly licensed DaVinci Resolve; no Resolve codecs or application are included.
- 更新检查默认关闭；启用后启动时每日最多检查一次。私库访问需要用户自行授权只读令牌，并仅存入 macOS 钥匙串。仅将有合格 arm64 DMG 的版本识别为可安装更新；源码或仅 ZIP 的发布不触发安装更新。下载由用户主动发起且核对 SHA-256，不静默安装或削弱系统安全。  
  Update checking is opt-in; checks occur on launch, at most once per day. Private release access requires a user-authorized read-only token stored only in the macOS Keychain. Only a release with a qualified arm64 DMG is an installable update; source-only or ZIP-only releases are ignored. Downloads are user-initiated and SHA-256 verified; no silent installation or weakening of system security.

## Platform compatibility / 平台兼容

| Platform<br>平台 | Status<br>状态 |
|---|---|
| Apple Silicon Mac (arm64), macOS 15.0+ | Build target; tested on M1 Pro macOS 27.3; macOS 15 runtime pending<br>本版构建目标15.0；M1 Pro/macOS 27.3 已实测，macOS 15 实机待验 |
| Intel Mac (x86_64) | Not supported<br>不支持 |
| macOS below 15.0 | Not supported by this build<br>本版不支持 |
| Windows (all architectures) | **Not supported**<br>**完全不支持** |
| Linux, Android, iOS | Not supported<br>不支持 |

## Build and compatibility
0.7.8 historical verified minimum runtime: Apple Silicon (arm64) macOS 27.3+. See PORTABLE-BUILD.md for exact dependency versions, provenance and build steps; the runtime tree is included in the DMG. Copy the runtime subdirectories from its Resources into runtime/ and run `zsh ./build-release-ready.sh` using Apple's Xcode command-line tools and the supported SDK. Included tests use synthetic fixtures only. The unchanged 0.7.5 media pipeline was verified on the developer's M1 Pro; 0.7.6 retests the public updater. The app was previously verified with a renamed/moved bundle and an isolated HOME/PATH, 82 Mach-O dependencies confined to bundle/system, real qualified Sony and OSV samples, and an actual update settings panel. Other OS/hardware combinations are not claimed.

0.7.8 历史发行包实际最低运行版本为 Apple Silicon Mac（arm64）macOS 27.3 及更高版本。`PORTABLE-BUILD.md` 记录依赖、来源及构建方式；运行时内置在 DMG 中，可从应用 Resources 复制相应目录至 runtime/。未改变的 0.7.5 媒体链路已在 M1 Pro 实测；0.7.6 直接重测公开更新。此前已实测移位应用、隔离 HOME 和 PATH、82 个 Mach-O 依赖闭包、合格 Sony 与 OSV 样片及更新设置面板。不宣称其他系统或硬件已支持。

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

## 0.7.8 · RAW archival replacement / RAW 归档替换

RAW conversion remains export-only until the separate qualified, explicitly confirmed archival workflow passes decoded quality and isolated Resolve actual path replacement tests. Eligible RAW may be moved to a same-volume protected backup; a legitimate MOV is installed at the same stem in the original folder. Production project relinking is manual; RAW ISO/white balance/development controls are not retained. A separate post-install relink and irreversible confirmation are mandatory before protected RAW deletion. Unknown or unsupported formats, same-extension RAW and failed evidence remain export-only. No automatic original deletion.

RAW 默认仅独立导出。仅符合专门资格、画质验证和真实隔离达芬奇重连后，才可由用户明确确认归档替换；原 RAW 同卷保护备份、原目录同名合法 MOV，正式工程须手动重新链接。RAW ISO、白平衡、显影控制无法保留。落地后须再次真实重连验收及单独不可逆确认方可清退。当前转码规则图见本文上方。

RAW archival eligibility has no forced size-reduction or target bitrate threshold. Even equal/larger qualified ProRes MOV may be explicitly chosen for editing convenience after all technical, quality and actual relink gates pass. Source/output sizes and difference are shown before the user decides. Ordinary video low-bitrate protection is unchanged.

RAW 归档替换不强制要求体积缩小或码率收益。只要资格、技术画质和实际重连验收均通过，即使 ProRes 成品与 RAW 一样大或更大，用户仍可以为易剪辑性选择替换；确认前显示原片与成品大小、差额。普通视频低码率保护不变。


Shrinkroom handles file-level replacement, not RAW references in your production Resolve projects. Expand “How to replace in Resolve” in the app for the instructions. Production Resolve workflow: back up and open each relevant project; find the original RAW in the Media Pool, select Replace Clip and choose the installed legitimate MOV; check frame count/start timecode, edit points, audio and color. An isolated test does not change any production project. Only confirm permanent RAW retirement after checking every relevant project and the installed-output test. If problems arise, restore RAW in Shrinkroom then Replace Clip back to the restored original.

缩印室负责文件级替换，不会自动修改正式达芬奇工程中的 RAW 素材引用。软件内可展开「如何在达芬奇中完成替换」。正式达芬奇工程操作：先备份并打开正确工程；在媒体池中找到原 RAW，右键 Replace Clip（替换片段）并选择实际落地的合法 MOV；核查帧数、起始时间码、剪辑点、音轨、色彩。隔离重连验收不修改正式工程。所有相关正式工程及落地验证通过后才主动确认清退；若有问题，先在缩印室恢复 RAW，再用 Replace Clip 指回恢复后的原路径。


0.7.8 uses the same byte-identical FFmpeg, GPAC, OSV2MKV and Python runtime (851 manifest entries) and license notices as 0.7.7; the corresponding third-party source and licenses remain the unchanged 0.7.6 release asset linked above. The new project-owned RawArchiveFrameProbe source is included in this repository.

0.7.8 第三方运行时及许可证和 0.7.7 逐项一致（851 项记录）；第三方对应源码及许可证沿用上方已公开的 0.7.6 资产。新增 RawArchiveFrameProbe 属项目自有源码，已包含在本仓库。
