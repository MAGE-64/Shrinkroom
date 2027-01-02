# 0.7.11 — unchanged third-party runtime

The app and native helpers retain macOS 15.0 deployment targets. FFmpeg, GPAC, OSV2MKV and Python are unchanged from the verified 0.7.9/0.7.10 runtime. Resource directories are read-only during normal runtime; the controlled Python entry points use -IB and disable bytecode writes. Caches and work products must remain outside the app. macOS 15 physical runtime remains unverified.

# 0.7.10 candidate — reused validated 0.7.9 runtime

The arm64 app and helpers were rebuilt with macOS 15.0 deployment targets. FFmpeg, GPAC, OSV2MKV and CPython runtime are byte-identical to the verified 0.7.9 bundle. Actual previous runtime constraints and licensing remain unchanged. macOS 15 physical runtime remains unverified.

# 0.7.9 compatibility build — actual macOS 15 runtime pending

This release build uses explicit macOS 15.0 deployment targets for project Swift and minimum app version; the already rebuilt FFmpeg and GPAC use explicit 14.0 targets, compatible with the intended 15.0 floor. OSV2MKV/Python remain unchanged at 11.0 targets. macOS 15.0 is the planned minimum, not yet qualified on a physical machine running that OS. Actual M1 Pro macOS 27.3 tests and static Mach-O review do not replace testing on macOS 15. The build does not add software H.264/HEVC/ProRes/RAW/AAC decoder implementations or change prior rights constraints.

## 0.7.9 rebuilt runtime evidence

Same existing source archives and licenses, explicit compiler/linker deployment min 14.0 for FFmpeg/GPAC. Swift App/helpers and Info.plist use 15.0. Runtime minimum is determined by the complete package. New hashes (after ad-hoc signatures):
- FFmpeg: a4596397df1b05753cd44a4de14f2b0d7192536dddb0c08c704de747f90f7bde
- FFprobe: f2ecf040b5562b442886191940abd5f07a0fb33215bba43843eb257f59b50693
- GPAC MP4Box: f4ae5fdfd655acb8dd15d70916d09d804f2dde6af499fe7298e60a933d6abd3c
- GPAC libgpac: fb94b0aac78a6c24dae55cfaec49e6f3b2525e7f72ca10004d00687432c353eb

FFmpeg old/new inventories were compared and exactly equal (485 decoder inventory entries and 171 encoder inventory entries by name; includes coded inventory records); disabled H.264/HEVC/ProRes/RAW/AAC decoders and software ProRes/AAC encoders stay absent. Rebuild recipes and observed configure files are updated in the corresponding runtime folders. The historical 0.7.6/0.7.8 binary hashes below are reference only, not these rebuilds. The corresponding existing source/license package and updated recipes/configuration are linked in docs/runtime-build/README.md; do not reuse the old binary build configuration.

# Historical Shrinkroom 0.7.6 portable arm64 build

Runtime requirements: supported Apple Silicon macOS 27.0+; no Homebrew, no Python installation, no GPAC installation, no OSV installation. DaVinci Resolve is separately installed and licensed by the user and only needed for supported RAW formats. Codex/DeepSeek Harness are optional MCP caller clients; ordinary GUI/CLI is independent. Generic MCP configuration is generated without an installed client. No live private GitHub credential or remote release is needed for local use. Do not use this evidence as a patent clearance or notarization claim.

## Exact components and build provenance

- FFmpeg/FFprobe 9.0.2, LGPL-2.1-or-later. Independent reduced build from unchanged official source, using `--disable-encoder=prores,prores_aw,prores_ks,aac --disable-decoder=h264,hevc,prores,prores_raw,aac,aac_fixed,aac_latm`: FFmpeg SHA256 `837eb5da1b440c457b0f7785bf2cc478bf70c784746b4f585d50edabfd309fb8`, FFprobe `c14612e39c6d35b7bfdb705e9ffbc8e497a4dfc0dfd49a520839eb867b1d1375`. Seven original decoder entries and their dependent IMM5 are removed; 483 remaining decoder entries and VideoToolbox encoder paths remain; codec patent and product distribution permissions remain independently unresolved. `runtime/FFmpeg` includes source archive/build instructions/config/disclosure. Hardware encoding unchanged.
- GPAC upstream `v26.07.0` reports `26.07-revrelease`, LGPL-2.1-or-later, exact source SHA256 `57822c1a74dcb83d76ff1f671e1b4fae2e7614e8194a5adb9f20661e0e9421dd`. This is a minimal ISO BMFF build, not Homebrew revision 2, with no Homebrew or non-system library references. MP4Box is a separate executable with replaceable dynamic `libgpac.dylib`. Source, configure log, config and reproducible command included. Verified actual Sony remux workflow; no claims about GPAC features omitted by configuration.
- Python 3.14.7 from official PSF signed/notarized macOS package https://www.python.org/ftp/python/3.14.7/python-3.14.7-macos11.pkg, SHA256 `70c5239ad2d62925d2947e46921d0ddd3d35be3d2f0a2d50db33da507dbcb419`. Only arm64 interpreter core, Python stdlib, systems-linked extension modules shipped. Optional unused OpenSSL/Tk/curses/zstd binary extension modules deliberately omitted; no dependent external libraries. Actual interpreter executable is the package's internal Python.app main, relocated beside its lib by rewriting framework install name and ad-hoc signing; installer signature receipt preserved separately (the relocated runtime is not PSF signed or Apple notarized as an application). PSF license and official source archive enclosed. `hashlib` uses included built-in algorithms.
- PyYAML 6.0.3 pure-Python implementation directly from upstream tagged source (MIT), no libyaml extension required; source and license enclosed. Source SHA `c7b45011e052458ae79015d5eea3046c37d099023d4b253dde26ee1c29ea2f36`.
- OSV2MKV v0.2.0 upstream release macOS arm64 binary unchanged SHA256 `ce47cb5415862474345ec66df765e018bd3e25f41e6d63d8e972e55438650be2`; release archive SHA256 `05d9ca9cb3c9915bd84977b3cbe618f464ec80bccc874e72138fb490f5985265`, checked against its published checksum. MIT. Full tagged source, Cargo.lock, all 43 locked crates as registry source archives verified by Cargo.lock checksums, original notices (incl. exact Rust standard lib copyright and licenses extracted from matching rustc 1.98.0 toolchain, commit `88d9e12ae178fab0fb5cc050a94da85685d449ea`) enclosed. r-efi is non-macOS target code; upstream source, README/AUTHORS included. Upstream release is built with `cargo build --release --locked --target aarch64-apple-darwin`. No rebuild or resign of fixed OSV executable; byte identity enforced before each use. Use `--ffmpeg` adapter and explicit package absolute `--ffprobe` path.

## Build on a development Mac (no Homebrew installs)

1. Obtain Xcode command-line tooling / macOS27 SDK legally through Apple; these compile-time tools are not runtime dependencies. Use the versioned Sources/ and the qualified runtime/ tree with source and licenses. Run `zsh ./build-release-ready.sh` from this directory. This writes to an isolated new `work/build.*` and `outputs-release-ready/`. It never replaces the installed user application or source files. Copy the named runtime directories from the verified DMG Resources into runtime/.
2. To recreate the Python subset: fetch the official package above, check literal SHA and `pkgutil --check-signature`. Keep the file in `source-archives/`. `pkgutil --expand-full source-archives/python-3.14.7-macos11.pkg work/python-pkg`; extract official PyYAML source `tar -xf source-archives/pyyaml-6.0.3.tar.gz -C work`; run `python3 stage-python.py` with a fresh runtime/Python path. Copy PSF/source archives and notices into staged runtime as already provided. No system install. CPython and PyYAML tagged source URLs are python.org FTP path `Python-3.14.7.tar.xz` and https://github.com/yaml/pyyaml/archive/refs/tags/6.0.3.tar.gz.
3. To recreate GPAC in a fresh local build directory use `sh runtime/GPAC/rebuild-gpac.sh` with absolute path to its included `gpac-v26.07.0.tar.gz`. It builds from source and writes only under current directory, with no install step. To recreate FFmpeg reuse the included `rebuild-ffmpeg.sh` as appropriate; independently validate output before replacing the qualified runtime. For OSV use upstream fixed release, verify source/binary SHA; don't substitute a newly built executable without adapting and independently validating its identity.
4. Verify `codesign --verify --deep --strict <app>` and `runtime/Python/bin/python3.14 -IB verify-bundle.py <app> <manifest.json>`; graph scanner fails on any non-system dependency outside bundle and on any altered OSV binary. This preview uses local ad-hoc signing only, not Developer ID or Apple notarization; macOS may refuse launch. The owner elected not to enroll in the paid Apple Developer Program. No security mechanisms are bypassed. The system migration is not a determination of comprehensive codec patent or product authorization.

## Invocation

Run GUI normally; for CLI: `<app>/Contents/Resources/shrinkroom-cli --help`. For MCP obtain the config through Settings; the command explicitly points to the app-local executable and stdio Python server. If app location changes, generate a new client config. Never force-install MCP callers; user-granted scopes remain unchanged. Software updater only checks when explicitly enabled or manually requested, never auto-installs or overwrites. Private access requires the user to authorize a specific read-only GitHub token in Keychain; this was not activated during tests.



## 0.7.6 public updates

Public update checks now use the fixed GitHub release website and release assets, not the unauthenticated REST API. No login or token is required; only exact stable SemVer tags, exact arm64 DMG names, an unambiguous SHA-256 entry and verified bounded asset lengths qualify. The user initiates downloads and manually installs after verification. Private repository authorization remains optional and uses the previous authenticated REST flow; its prerelease switch only applies to private access. This does not bypass website restrictions or normal macOS security checks.

公开检查更新改用固定 GitHub 发布网页及资产，不使用匿名 REST API。无需登录或令牌；仅接受严格稳定版本号、精确 arm64 DMG 文件名、唯一 SHA-256 摘要和经过核验的有界资产长度。下载由用户主动触发，校验后手动安装；私有仓库认证为可选，沿用已授权 REST 流程，预发布选项只适用于私库。不绕过网页限制或 macOS 安全检查。
