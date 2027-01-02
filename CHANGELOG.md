# 0.7.11

- New reference presets: 4K100/119.88/120 at 120 Mbps, 1080p50/59.94/60 at 40 Mbps, 1080p239.76/240 at 120 Mbps. Existing low-rate gate and exact source specification retained.
- 新档位：4K100/119.88/120p 120 Mbps、1080p50/59.94/60p 40 Mbps、1080p239.76/240p 120 Mbps；原规格、低码率保护不变。
- Real qualified Sony native HEVC 100 and 119.88 fps strict hardware export, technical/three-frame quality and true isolated bidirectional Resolve relink passed; other unqualified profiles/layouts remain HOLD.
- Sony原生HEVC真实100/119.88p，严格硬件导出、技术、三帧及隔离双向重连通过；其他未验结构保留HOLD。
- Narrow Canon XFVC AVC 10-bit 4:2:2 HEVC export for actual 1080p239.76 Long-GOP/Intra, four PCM24 mono tracks, tmcd/cndm/private metadata, CPF; real 29.97 no-audio variant passed. Exact native frame counts and 240000/1001 preserved. Resolve observable equivalence on 59.94 editing timeline; no claim of native integer240 project support.
- Canon XFVC AVC10-bit422狭义真239.76帧间/帧内、四PCM24轨、tmcd/cndm/私有数据/CPF及29.97无音变体严格硬件和技术验收；原帧数及240000/1001保持，Resolve59.94编辑时间轴源成双向等价，不宣称整数240工程原生支持。
- Canon CPF exact-name companion, byte-exact verified copy and original preservation; queue and directory record association. Confirmed intra-frame queue warning and explicit removal of eligible confirmed clips only, without modifying source media or companions.
- CPF原名同目录伴随、逐字节核对、原件保留、队列和缩印记录关系；帧内提示和确认仅移除当前队列未处理已确认条目，不动磁盘。
- Real GUI file picker and Path Finder drag/drop, real queue-started hardware export, signature immutability after actual CLI/GUI runs; prevent Python bytecode caches inside Resources.
- 实际GUI添加/拖放及队列启动硬件导出、运行后签名包严格完整，禁止Resources内Python缓存。

# 0.7.10
- Qualified Sony XAVC native HEVC hvc1/Rext 4K 50p and 59.94p full-range 10-bit 4:2:2 with three video/PCM/RTMD tracks: strict confirmed hardware decoder and encoder, bounded reorder, exact packet timeline and metadata preservation, independent three exact-PTS seek samples, export only.
- 已验 Sony XAVC 原生 HEVC（hvc1/Rext、4K50p/59.94p、全范围10-bit 4:2:2、视频/PCM/RTMD三轨）新增强制硬解硬编、精确重排序与时间轴、私有数据保护和三处精确PTS抽帧验收；仅独立导出。其他未验原生格式继续 HOLD。
- Preserve/force HEVC accepted for qualified native Sony HEVC; forced AVC or chroma/depth downgrade rejected before encoding. Existing ordinary and Sony AVC policies and low-bitrate gate unchanged.
- 合格 Sony 原生 HEVC 保持编码或强制 HEVC；强制 H.264、降位深色度提前拒绝。普通及原 Sony AVC 规则、低码率门不变。
- One relative-path directory record with timestamped attempts, identities, sampled quality, lifecycle history and atomic verified updates. The record never permits automatic deletion; incompatible file transactions fail safely.
- 每个实际压缩素材目录一份《缩印记录》，相对路径、时间与时区、身份、验收/状态及历史、原子更新。记录不授权自动清退，不支持安全事务的卷明确拦截。
- Credit moved to lower-right of the software-update card. Apple Silicon macOS 15 minimum build target; macOS 15 end-to-end native validation remains pending.
- 作者署名移至软件更新卡右下角；macOS 15最低构建目标，15实机端到端仍待验证。

# 0.7.9
- Apple Silicon macOS 15.0 minimum build target; actual 27.3 host tests passed, macOS 15 real-system qualification pending.
- Apple Silicon macOS 15.0 最低构建目标；27.3 实机通过，macOS 15 完整实机验收待完成。
- Updated FFmpeg and GPAC deployment builds using identical existing source and codec selection; settings credit Created by MAGE64.
- 复用既有源码及编解码器选择，重编FFmpeg/GPAC；设置页显示 Created by MAGE64。

# 0.7.8
- Qualified Canon CRM and Sony X-OCN → ProRes LT archival workflow: actual quality and isolated relink gates, same-volume RAW backup, genuine same-stem MOV, restore and independent deletion confirmation. No forced size-savings threshold.
- 已核定的佳能 CRM、Sony X-OCN 的独立显影 ProRes LT 可由用户选择归档替换；真实画质、隔离重连、回退与再次确认清退。用户自行取舍尺寸收益。
- Update current-state text: You’re on the latest available release.
- 更新提示：当前已是可用最新发布版本。
- File-level installation is supported; production Resolve project references remain manual.
- 软件负责文件级替换；正式达芬奇工程素材引用需用户自行重连。

# 0.7.7
- Qualified exact AVC 10-bit 4:2:2 → hardware HEVC 10-bit 4:2:2 under Preserve and HEVC; reject forced AVC.
- H.264 10-bit 4:2:2 自动 HEVC，强制 H.264 冲突拒绝；保留原片、私有轨道与原验收门槛。

# 0.7.6

- Public release checks and verified downloads no longer call anonymous REST.
- 公开检查及校验下载不再依赖匿名 REST API；私库授权仍可选。

# 0.7.5

- System decoding for qualified H.264, HEVC, ProRes/RAW and AAC; seven native decoder entries and dependent IMM5 removed. No software video encoding fallback.
- Apple Silicon Mac only; ordinary custom geometry and fractional frame rates, protected metadata checks, canonical GitHub updates.
- 0.7.5 使用系统解码，保留硬件编码、原音轨、时间轴、OSV、Sony 私有元数据；普通素材支持自定义尺寸及帧率。
- Apple Silicon Mac 专用，Windows 不支持。DMG 本地 ad-hoc 签名，未公证。

# 0.7.4 preview
- Bundle Python/PyYAML, FFmpeg, GPAC/MP4Box and OSV2MKV with checked provenance and source/license notices.
- Reuse hardware-only compression engine and explicit OSV adapter.
- Opt-in update checks, private repository authorization, verified user-initiated download.
- Separate local profile migration; stable bundle identity.
- User-approved direct-distribution preview, ad-hoc signature, not Developer ID signed or Apple notarized. Public publication and patent/product rights review pending.

- 0.7.4 未公开候选修订：全界面统一间距；新配置按系统首选语言默认，已保存选择保留；DMG 成为主安装格式，ZIP 可选。

- 自有源码与文档采用 MIT License（2027 MAGE-64），明确 Shrinkroom for Mac 是 Apple Silicon macOS 独占构建，不支持 Windows；第三方许可及公开二进制发布门禁独立。

- Prepare canonical GitHub repository MAGE-64/Shrinkroom and prefer valid DMG updates; previous local binary remains unchanged until rebuilt and verified.
