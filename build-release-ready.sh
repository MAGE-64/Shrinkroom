#!/bin/zsh
set -euo pipefail
cd "${0:A:h}"
mkdir -p work outputs-release-ready
stage=$(mktemp -d "$PWD/work/build.XXXXXXXX")
app="$stage/缩印室 0.7.11.app"
mkdir -p "$app/Contents/"{MacOS,Resources} "$stage/Archive.iconset"
cp Sources/Info.plist "$app/Contents/"
cp Sources/*.py "$app/Contents/Resources/"
cp Sources/THIRD_PARTY_NOTICES.txt "$app/Contents/Resources/"
cp Sources/adapter Sources/shrinkroom-cli Sources/mcp-server "$app/Contents/Resources/"
/bin/chmod 755 "$app/Contents/Resources/adapter" "$app/Contents/Resources/shrinkroom-cli" "$app/Contents/Resources/mcp-server"
cp -R runtime/. "$app/Contents/Resources/"
cp LICENSE LICENSE-STATUS.md PORTABLE-BUILD.md "$app/Contents/Resources/"
cp Sources/Icon.swift.in "$stage/Icon.swift"
xcrun swift "$stage/Icon.swift" "$stage/Archive.iconset"
iconutil -c icns "$stage/Archive.iconset" -o "$app/Contents/Resources/Archive.icns"
xcrun swiftc -parse-as-library -swift-version 5 -target arm64-apple-macos15.0 Sources/App.swift Sources/Model.swift Sources/MCP.swift Sources/SpaceAndSetup.swift Sources/CandidatePaths.swift Sources/WorkflowGuide.swift Sources/ReviewPreview.swift Sources/Travel.swift Sources/Controls.swift Sources/Updater.swift Sources/UISpacing.swift Sources/LanguagePolicy.swift Sources/SourceCodecPolicy.swift -o "$app/Contents/MacOS/ArchiveStudio"
xcrun swiftc -parse-as-library -O -swift-version 5 -target arm64-apple-macos15.0 Sources/RawRenderWide.swift -o "$app/Contents/Resources/RawRenderWide"
codesign --force --sign - "$app/Contents/Resources/RawRenderWide"
for tool in SystemDecodeProbe SystemVideoEncode RawArchiveFrameProbe; do
  xcrun swiftc -parse-as-library -O -swift-version 5 -target arm64-apple-macos15.0 "Sources/$tool.swift" -o "$app/Contents/Resources/$tool"
  codesign --force --sign - "$app/Contents/Resources/$tool"
done
plutil -lint "$app/Contents/Info.plist"
# The signed resource tree is read-only during ordinary runtime, including
# direct developer imports without -B. Work/cache/profile directories are external.
find "$app/Contents/Resources" -type d -exec chmod a-w {} +
codesign --force --sign - "$app"
codesign --verify --strict "$app"
if [[ -e "outputs-release-ready/缩印室 0.7.11.app" ]]; then
    mv "outputs-release-ready/缩印室 0.7.11.app" "$stage/previous.disabled"
fi
mv "$app" outputs-release-ready/
echo "$PWD/outputs-release-ready/缩印室 0.7.11.app"
