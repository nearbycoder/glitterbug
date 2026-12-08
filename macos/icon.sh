#!/usr/bin/env bash
# Gives a Mac build its full-size icon. macOS 26 and later only show an app icon full size when it comes from an asset
# catalog; a plain .icns is shrunk onto a grey tile, and the Dock and Finder can show that (or Unity's stock PlayerIcon)
# for any copy of the app that has the same bundle id. So every build gets it, not just releases: macos/Glitterbug.icon
# (Icon Composer's format, needs Xcode 26+) is compiled into Assets.car, with a matching Glitterbug.icns for older macOS
# versions and the disk image. Usage: macos/icon.sh path/to/Glitterbug.app
set -euo pipefail
app=$1
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
xcrun actool "$here/Glitterbug.icon" --compile "$app/Contents/Resources" --app-icon Glitterbug --platform macosx \
  --target-device mac --minimum-deployment-target 12.0 --output-partial-info-plist "$tmp/icon.plist" > /dev/null
plutil -replace CFBundleIconFile -string Glitterbug "$app/Contents/Info.plist"
plutil -replace CFBundleIconName -string Glitterbug "$app/Contents/Info.plist"
rm -f "$app/Contents/Resources/PlayerIcon.icns"
