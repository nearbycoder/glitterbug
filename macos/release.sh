#!/bin/bash
# Makes both Mac downloads, Glitterbug-Mac.dmg (the drag-to-install window) and Glitterbug-Mac.zip: signed with your
# Developer ID, and notarized by Apple when you pass notarytool's sign-in options.
#
#   MAC_SIGN_IDENTITY='Developer ID Application: Your Name (TEAMID)' bash macos/release.sh Builds/Glitterbug.app build/release --keychain-profile PROFILE
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: MAC_SIGN_IDENTITY='Developer ID Application: …' bash macos/release.sh APP OUTPUT_DIR [--keychain-profile PROFILE]" >&2
  exit 2
fi
: "${MAC_SIGN_IDENTITY:?Set MAC_SIGN_IDENTITY to your Developer ID Application identity}"
source_app=$1
mkdir -p "$2"
output=$(cd "$2" && pwd)
shift 2
scripts=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "$output/.mac-release.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
app="$work/Glitterbug.app"
dmg="$work/Glitterbug-Mac.dmg"
zip="$work/Glitterbug-Mac.zip"

notarize() {
  local file=$1 id
  shift
  xcrun notarytool submit "$file" "$@" --wait --output-format plist > "$work/result.plist"
  id=$(plutil -extract id raw -o - "$work/result.plist")
  if [[ $(plutil -extract status raw -o - "$work/result.plist") != Accepted ]]; then
    xcrun notarytool log "$id" "$@" >&2 || true
    return 1
  fi
}

# ditto keeps the bundle's symlinks, permissions and extended attributes intact
ditto "$source_app" "$app"
xattr -cr "$app"
# macOS 26 and later only show an app icon full size when it comes from an asset catalog; a plain .icns is shrunk onto a
# grey tile. Compile macos/Glitterbug.icon (Icon Composer's format, needs Xcode 26+) into Assets.car, with a matching
# Glitterbug.icns that older macOS versions and the disk image use.
xcrun actool "$scripts/Glitterbug.icon" --compile "$app/Contents/Resources" --app-icon Glitterbug --platform macosx \
  --target-device mac --minimum-deployment-target 12.0 --output-partial-info-plist "$work/icon.plist" > /dev/null
plutil -replace CFBundleIconFile -string Glitterbug "$app/Contents/Info.plist"
plutil -replace CFBundleIconName -string Glitterbug "$app/Contents/Info.plist"
python3 "$scripts/sign_app.py" "$app" "$MAC_SIGN_IDENTITY"
if [[ $# -gt 0 ]]; then
  ditto -c -k --keepParent "$app" "$work/game.zip"
  notarize "$work/game.zip" "$@"
  xcrun stapler staple "$app"
  spctl --assess --type execute --verbose=2 "$app"
fi
ditto -c -k --sequesterRsrc --keepParent "$app" "$zip"
uv run --script "$scripts/installer.py" "$app" "$dmg"
codesign --force --timestamp --identifier com.nearbycoder.glitterbug.dmg --sign "$MAC_SIGN_IDENTITY" "$dmg"
if [[ $# -gt 0 ]]; then
  notarize "$dmg" "$@"
  xcrun stapler staple "$dmg"
  spctl --assess --type open --context context:primary-signature --verbose=2 "$dmg"
else
  echo "Signed, but not notarized. Macs will warn people the first time they open it."
fi
codesign --verify --strict "$dmg"
mv -f "$zip" "$dmg" "$output/"
echo "Mac downloads are ready in $output"
