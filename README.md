# OpenUsage

English | [简体中文](README.zh-CN.md)

An always-on-top, lightweight desktop usage dock for local AI coding tools on Linux, macOS and Windows, with presentation and meters aligned with [Orca](https://github.com/stablyai/orca)'s usage design.

![OpenUsage on macOS](assets/preview-macos.png)

## The koi and the open arc

<img src="assets/openusage.png" width="96" alt="Orange koi beneath a golden arc">

The icon draws on the Chinese wish **日日有余** (*rì rì yǒu yú*), “may you have something left over every day.” Fish (鱼) and surplus (余) share the same sound. The golden arc above the koi traces both a bent fishing rod and a quota meter. Its open ends leave a little room, just like the allowance you want to keep for later.

[Download v0.3.9](https://github.com/Sun-Shun/OpenUsage/releases/tag/v0.3.9) · [Installation guide for AI agents](INSTALL_FOR_AGENTS.md)

## Features

- **Themes** — Choose Apricot, Jade, Sky, Iris, Rose or Porcelain in Settings. Background transparency defaults to 15%. Choose 0%, 15%, 30% or 45% without dimming text or icons. Controls sit on the left on macOS and on the right on Linux and Windows.

- **Unified Meters & Threshold Colors**: Choose **已用** (Used) or **剩余** (Remaining) in Settings. Bar fill follows your choice and colors reflect consumption (`<80%` theme color, `80%–89%` yellow, `>=90%` red).
- **Title bar** — Click once for a single strip at the current width. Double-click for a grid of quota rings that fits the visible accounts. Drag its lower-right corner horizontally for columns, vertically for rows or diagonally for zoom. Settings → Display → Mini size also adjusts zoom from 75% to 200%. Double-click that corner or choose Auto to reset. Click either summary to restore the window. Each account shows its total quota when available, otherwise its tightest limit or local usage. Scroll to see overflow. Choose Compact or Detailed in Settings.
- **Multiple accounts**: In **Settings → Accounts → Add extra account**, add a named Codex account through the official browser login or register an existing Claude Code `CLAUDE_CONFIG_DIR`. Additional Codex cards show live quota. Claude Code cards reflect each directory’s login status and local history. They show a quota when a local record includes one. Removing a Claude Code profile from the panel leaves its files and login in place.
- **Auto-Discovery of Local AI Tools**: Automatically scans `usage_dock/providers/*.py` and `~/.config/usage-dock/providers/*.py` on refresh. Tools without usage data are hidden by default. Manage detected tools in Settings.
- **Custom 7-Day Budgets**: For pay-as-you-go / spend-based tools (like Claude, Gemini, Cline, Aider), set an optional USD budget in Settings to render a percentage progress bar alongside cost & token counts.
- **Smooth Drag & Resize**:
  - Drag the title bar to move the dock.
  - Drag `⋮` on the left of any card to reorder tools as neighboring cards slide aside.
  - Drag `◢` in the bottom-right corner to resize.
- **Fast Non-Blocking Refresh**: Parallel provider collection with incremental UI updates and configurable refresh intervals (`5s` / `15s` / `30s` / `60s`).

On first launch, check the local Codex sign-in under **Settings → Accounts**. Existing ChatGPT sign-ins show the plan and a masked address. If Codex is signed out, choose **登录本机账号** to authorize it in your browser. **添加额外账号** adds an independent Codex login or a separate Claude Code configuration.

To create a separate Claude Code profile, run `CLAUDE_CONFIG_DIR="$HOME/.claude-work" claude auth login`, complete sign-in, and select `~/.claude-work` when adding the profile. Use the same `CLAUDE_CONFIG_DIR` when launching Claude Code with that account. Cursor and Antigravity use their existing local sign-ins.

---

## Installation & Quick Start

Open **Settings → Language** to switch between 中文 and English. Changes apply immediately and persist across restarts. Existing installations default to Chinese.

### Windows x64

Extract the entire `OpenUsage-0.3.9-Windows-x64.zip` archive to a permanent folder and start `OpenUsage.exe`. Keep the adjacent `runtime` and application files together. Python and GTK are included. Windows editor profiles are read from `%APPDATA%`. Enable **Open at login** in Settings to launch automatically for your Windows user. To print usage in PowerShell, run `.\runtime\bin\python.exe main.py --dump` in the extracted folder.

### Linux

For the source archive, extract it, install the dependencies below and run `./install.sh` inside the extracted folder. Keep the folder in place for the launcher.
Python 3.10+ and GTK3 (`PyGObject`):

```bash
# Ubuntu / Debian
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 librsvg2-common python3-secretstorage

# Fedora
sudo dnf install python3-gobject gtk3 python3-secretstorage

# Arch Linux
sudo pacman -S python-gobject gtk3 python-secretstorage
```

```bash
git clone https://github.com/Sun-Shun/OpenUsage.git
cd OpenUsage

# Install desktop launcher & `usage-dock` command into ~/.local/bin
./install.sh

# Launch the desktop dock
python3 main.py

# Or print a one-shot CLI summary
python3 main.py --dump
```

The Linux installer adds the OpenUsage launcher with the current app icon. Login startup is available in Settings.

### macOS

Download the `macOS-arm64.dmg` asset from [GitHub Releases](https://github.com/Sun-Shun/OpenUsage/releases), open it in Finder, and drag **OpenUsage** into **Applications**. The preview build bundles Python and GTK and supports Apple Silicon on macOS 15 or later. The preview uses ad hoc signing and has no Apple notarization. If macOS blocks the initial launch, see [Apple's instructions for opening an app from an unidentified developer](https://support.apple.com/en-us/102445).

#### Run from source

```bash
brew install gtk+3 pygobject3
git clone https://github.com/Sun-Shun/OpenUsage.git
cd OpenUsage
./install.sh
open ~/Applications/OpenUsage.app
```

OpenUsage appears near the bottom of the primary display. You can also open it from `~/Applications` in Finder, use the `×` button to quit, and enable **登录后自动打开** in Settings to launch it when you log in. Use `~/.local/bin/usage-dock --dump` for the terminal summary. The launcher uses the matching Homebrew Python and runs from this checkout. Rerun `./install.sh` after moving the checkout or switching Python versions.

Cursor, VS Code extensions, Windsurf, and Kiro also check `~/Library/Application Support` for local data. OpenUsage reads Antigravity quotas with the installed CLI's `agy usage --json` command using its current login. For other tools, the card shows the local records the tool provides, such as session counts, tokens, or costs.

---

## Supported Tools

| Tool | Local Detection Source | Displayed Data |
| --- | --- | --- |
| **Cursor** | Local login / `state.vscdb` | Current-period API / Auto / Total %, reset countdown, team pooled quota |
| **Codex** | `~/.codex/sessions/**/rollout-*.jsonl` | Latest session `5h` / `wk` quota % and reset countdown |
| **Antigravity** | `agy usage --json` / local proxy logs | Gemini and Claude/GPT 5-hour and weekly account quotas, or local proxy usage |
| **Claude Code** | `~/.claude`, local proxy logs / Zhipu plan | Zhipu `5h` / `wk` quota, local proxy `5h` / `7d` cost & tokens, or transcripts |
| **Gemini CLI** | `~/.gemini` | Local proxy `5h` / `7d` cost & tokens |
| **OpenCode** | `~/.local/share/opencode/opencode.db` / `~/.opencode` | Session count, tokens & cost (or proxy fallback) |
| **GitHub Copilot** | Copilot CLI session-state / Copilot Chat transcripts | Local session counts |
| **Cline** | VS Code / Cursor Cline and Cline Chinese extensions / `~/.cline` | `5h` / `7d` cost & tokens from `taskHistory.json` |
| **Roo Code** | VS Code / Cursor `rooveterinaryinc.roo-cline` | `5h` / `7d` cost & tokens from `taskHistory.json` |
| **Kilo Code** | VS Code / Cursor `kilocode.kilo-code` | `5h` / `7d` cost & tokens from `taskHistory.json` |
| **Windsurf** | `~/.codeium/windsurf` / `~/.config/Windsurf` | Cascade local session count |
| **Aider** | `~/.aider*` / `aider` binary | Cost, tokens & count from `~/.aider/analytics.jsonl` |
| **Continue** | `~/.continue` | Local session count |
| **Kiro** | `~/.kiro` / `~/.config/Kiro` | Installation detection |
| **Qwen Code** | `~/.qwen` / `qwen` binary | Local proxy `5h` / `7d` cost & tokens |

---

## Extending OpenUsage

### Option 1: Import a JSON Feed
Choose **导入工具 JSON** in Settings or place a `.json` file in `~/.config/usage-dock/feeds/`. OpenUsage reads the supplied usage on refresh. To keep the figures current, write updated data to the installed feed (see [examples/grok.json](examples/grok.json)).

```json
{
  "id": "grok",
  "name": "Grok",
  "mark": "G",
  "plan": "Super",
  "windows": [
    {"key": "session", "label": "5h", "usedPercent": 12, "resetsAt": 1796300000}
  ]
}
```

### Option 2: Drop a Python Provider
Copy [examples/sample_provider.py](examples/sample_provider.py) to `~/.config/usage-dock/providers/` and export `PROVIDER` implementing `detect()` and `read()`.

---

## Development & Tests

```bash
python3 -m unittest discover -s tests -v
```

To rebuild the macOS disk image, use Homebrew's Python with GTK3 and `pygobject3` installed. Install the packaging tools in a virtual environment that inherits Homebrew's Python packages:

```bash
python3 -m venv --system-site-packages .venv-release
.venv-release/bin/python -m pip install 'pyinstaller>=6.12,<7' certifi
OPENUSAGE_BUILD_PYTHON=.venv-release/bin/python ./packaging/macos/build.sh
```

The `.app`, `.dmg`, and SHA-256 checksum are written to `dist/macos/`.

## License

[MIT](LICENSE)
