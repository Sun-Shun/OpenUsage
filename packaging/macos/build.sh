#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
python="${OPENUSAGE_BUILD_PYTHON:-python3}"
version="$("$python" -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')"
arch="$(uname -m)"
ca_bundle="$("$python" -m certifi)"

iconset="build/macos/OpenUsage.iconset"
mkdir -p "$iconset"
for size in 16 32 128 256 512; do
  sips -z "$size" "$size" assets/macos-icon.png --out "$iconset/icon_${size}x${size}.png" >/dev/null
  sips -z "$((size * 2))" "$((size * 2))" assets/macos-icon.png --out "$iconset/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$iconset" -o build/macos/OpenUsage.icns

"$python" -m PyInstaller --noconfirm --windowed --name OpenUsage \
  --icon "$PWD/build/macos/OpenUsage.icns" \
  --osx-bundle-identifier com.sun-shun.openusage \
  --collect-submodules usage_dock.providers \
  --runtime-hook packaging/macos/runtime.py \
  --add-data "$ca_bundle:." \
  --workpath build/macos --specpath build/macos --distpath dist/macos \
  main.py

app="dist/macos/OpenUsage.app"
plist="$app/Contents/Info.plist"
plutil -replace CFBundleShortVersionString -string "$version" "$plist"
plutil -replace CFBundleVersion -string "$version" "$plist"
plutil -insert LSUIElement -bool YES "$plist"
plutil -insert LSMinimumSystemVersion -string '15.0' "$plist"
notices="$app/Contents/Resources/Licenses"
"$python" packaging/macos/notices.py build/macos/OpenUsage/Analysis-00.toc "$notices"
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"

staging="$(mktemp -d "${TMPDIR:-/tmp}/openusage-dmg.XXXXXX")"
trap 'rm -rf "$staging"' EXIT
ditto "$app" "$staging/OpenUsage.app"
ln -s /Applications "$staging/Applications"
dmg="OpenUsage-${version}-macOS-${arch}.dmg"
hdiutil create -ov -volname OpenUsage -format UDZO -srcfolder "$staging" "dist/macos/$dmg"
hdiutil verify "dist/macos/$dmg"
(cd dist/macos && LC_ALL=C shasum -a 256 "$dmg" > "$dmg.sha256")
