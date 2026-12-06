#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "$(uname -s)" == "Darwin" ]]; then
  # The Homebrew bindings only work with the Python versions they were built for.
  candidates=()
  if command -v brew >/dev/null 2>&1; then
    prefix="$(brew --prefix)"
    for bindings in "$prefix"/opt/pygobject3/lib/python*/site-packages/gi; do
      [[ -d "$bindings" ]] || continue
      version="${bindings%/site-packages/gi}"
      version="${version##*/python}"
      candidates+=("$prefix/opt/python@$version/bin/python$version")
    done
  fi
  candidates+=("$(command -v python3 || true)")
  for python in "${candidates[@]}"; do
    [[ -x "$python" ]] || continue
    if "$python" -c 'import sys, gi; assert sys.version_info >= (3, 10); gi.require_foreign("cairo"); gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' 2>/dev/null; then
      cd "$ROOT"
      exec "$python" -m usage_dock.macos
    fi
  done
  echo 'Install GTK3 and PyGObject with Homebrew, then rerun ./install.sh:' >&2
  echo '  brew install gtk+3 pygobject3' >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required." >&2
  exit 1
fi

if ! python3 -c "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk" 2>/dev/null; then
  echo "GTK3 (PyGObject) not found. Install system packages first:" >&2
  echo "  Ubuntu/Debian: sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0" >&2
  echo "  Fedora:        sudo dnf install python3-gobject gtk3" >&2
  echo "  Arch:          sudo pacman -S python-gobject gtk3" >&2
  exit 1
fi

if ! python3 -c "import secretstorage" 2>/dev/null; then
  echo "Installing optional keyring reader (secretstorage)..."
  python3 -m pip install --user secretstorage || true
fi

mkdir -p "$HOME/.local/share/applications" "$HOME/.local/bin"
cat > "$HOME/.local/share/applications/usage-dock.desktop" <<EOF
[Desktop Entry]
Name=用量
Comment=挂在桌面上的本地 AI 工具用量
Exec=python3 $ROOT/main.py
Icon=utilities-system-monitor
Terminal=false
Type=Application
Categories=Utility;
StartupNotify=false
EOF

cat > "$HOME/.local/bin/usage-dock" <<EOF
#!/usr/bin/env bash
exec python3 "$ROOT/main.py" "\$@"
EOF
chmod +x "$HOME/.local/bin/usage-dock"

if command -v systemctl >/dev/null 2>&1 && systemctl --user status >/dev/null 2>&1; then
  mkdir -p "$HOME/.config/systemd/user"
  cat > "$HOME/.config/systemd/user/usage-dock.service" <<EOF
[Unit]
Description=OpenUsage Desktop AI Usage Dock
After=graphical-session.target

[Service]
Type=simple
ExecStart=$(command -v python3) $ROOT/main.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=graphical-session.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable --now usage-dock.service
  echo "  Background service: enabled & running (systemctl --user status usage-dock)"
fi

echo "Installed!"
echo "  Run CLI dump:  usage-dock --dump"
echo "  Launch dock:   usage-dock"
