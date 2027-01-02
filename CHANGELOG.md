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
