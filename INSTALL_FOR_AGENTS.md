# Install OpenUsage v0.3.10 for the current user

Use this guide when the user asks you to install OpenUsage. This is a desktop app. Detect the OS, CPU and existing installation first. Use the matching asset from [Sun-Shun/OpenUsage v0.3.10](https://github.com/Sun-Shun/OpenUsage/releases/tag/v0.3.10). This release is a preview. The examples below are for a fresh install.

## Before installing

- For upgrades, quit OpenUsage, preserve the previous app or directory for rollback and keep `~/.config/usage-dock` intact. Never merge two Windows runtimes. If a destination exists, do not silently overwrite it.
- Use a fresh download directory. Download the asset and `SHA256SUMS` from the same tag. Stop on any download or checksum failure. Run the app as the desktop user. Only system package installation may require elevated privileges.
- Leave login items, language, theme and tool accounts unchanged unless requested. User-installed Python providers in `~/.config/usage-dock/providers` run as code on refresh. Never install third-party providers as part of setup.

## macOS, Apple Silicon, macOS 15+

Check `uname -m` and `sw_vers -productVersion`. The DMG bundles GTK and Python. For Intel Macs or older systems, report that this binary is unsupported.

```bash
set -eu
base=https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.10
file=OpenUsage-0.3.10-macOS-arm64.dmg
curl -fLO "$base/$file"
curl -fLO "$base/SHA256SUMS"
grep -F "  $file" SHA256SUMS | shasum -a 256 -c -
dest="$HOME/Applications/OpenUsage.app"
test ! -e "$dest"
mkdir -p "$HOME/Applications"
mountpoint=$(mktemp -d)
hdiutil attach -readonly -nobrowse -mountpoint "$mountpoint" "$file"
trap 'hdiutil detach "$mountpoint"' EXIT
ditto "$mountpoint/OpenUsage.app" "$dest"
codesign --verify --deep --strict "$dest"
open "$dest"
```

The app is ad hoc signed and has no Apple notarization. If macOS blocks launch, leave security settings intact and let the user review the app in System Settings → Privacy & Security.

## Windows x64, PowerShell

Check the OS architecture with `[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture`. Keep the entire extracted folder together.

```powershell
$ErrorActionPreference = 'Stop'
$base = 'https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.10'
$file = 'OpenUsage-0.3.10-Windows-x64.zip'
Invoke-WebRequest "$base/$file" -OutFile $file
Invoke-WebRequest "$base/SHA256SUMS" -OutFile SHA256SUMS
$hash = (Get-FileHash $file -Algorithm SHA256).Hash.ToLowerInvariant()
if ((Get-Content SHA256SUMS) -notcontains "$hash  $file") { throw 'Checksum mismatch' }
$dest = Join-Path $env:LOCALAPPDATA 'Programs\OpenUsage'
if (Test-Path $dest) { throw 'Existing install, preserve it before upgrading' }
Expand-Archive -LiteralPath $file -DestinationPath (Split-Path $dest)
Start-Process (Join-Path $dest 'OpenUsage.exe') -WorkingDirectory $dest
```

## Linux desktop, Python 3.10+ and GTK 3

Check `python3 --version`. Install missing system dependencies using the distribution packages in the [Linux section](https://github.com/Sun-Shun/OpenUsage/blob/v0.3.10/README.md#linux). On Debian or Ubuntu use `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 librsvg2-common python3-secretstorage`. Keep the extracted source in place because the launcher references it.

```bash
set -eu
base=https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.10
file=OpenUsage-0.3.10-linux-source.tar.gz
curl -fLO "$base/$file"
curl -fLO "$base/SHA256SUMS"
grep -F "  $file" SHA256SUMS | sha256sum -c -
dest="$HOME/.local/opt/OpenUsage-0.3.10"
mkdir -p "$HOME/.local/opt"
mkdir "$dest"
tar -xzf "$file" --strip-components=1 -C "$dest"
cd "$dest"
./install.sh
test -x "$HOME/.local/bin/usage-dock"
if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
  nohup "$HOME/.local/bin/usage-dock" >/dev/null 2>&1 &
fi
```

## Verify and report

Confirm the dock opens and Settings is accessible. On a headless Linux host, report that GUI verification is pending. An empty list can mean no usage data yet. Let the user complete any browser sign-in in Settings → Accounts. Never request passwords, tokens or session files. Report the version, install path, checksum result and launch status without exposing account data. If an upgrade fails, restore the preserved app or rerun the previous Linux directory's installer.
