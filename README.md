<div align="center">
  <img src="assets/openusage.png" width="80" alt="OpenUsage">
  <h1>OpenUsage</h1>
  <p>A desktop usage monitor for AI tools</p>
  <p>English | <a href="README.zh-CN.md">简体中文</a></p>
</div>

See quota, reset times and local usage across Codex, Claude Code, Antigravity and other AI tools without leaving your desktop.

**[v0.3.12 preview](https://github.com/Sun-Shun/OpenUsage/releases/tag/v0.3.12)** · [Install with an agent](#agent) · [Supported tools](#tools) · [SHA-256](https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.12/SHA256SUMS)

| Platform | Download | Installation |
| --- | --- | --- |
| macOS 15+ · Apple Silicon | [DMG](https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.12/OpenUsage-0.3.12-macOS-arm64.dmg) | Drag OpenUsage to Applications. [Signing details](#macos) |
| Windows x64 | [ZIP](https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.12/OpenUsage-0.3.12-Windows-x64.zip) | Extract the entire folder and run `OpenUsage.exe` |
| Linux | [Source archive](https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.12/OpenUsage-0.3.12-linux-source.tar.gz) | Install [dependencies](#linux), then run `./install.sh` |

<a id="agent"></a>

## Install or upgrade with an AI agent

Copy this prompt into an agent with access to your local terminal.

```text
Read the OpenUsage v0.3.12 installation guide at
https://raw.githubusercontent.com/Sun-Shun/OpenUsage/v0.3.12/INSTALL_FOR_AGENTS.md
Detect my OS, CPU architecture and existing installation. Install or upgrade for the current user.
Verify SHA-256. Preserve settings and back up the old version. Stop on incompatibility or a failed check.
Check that the dock and Settings open. Report the version, path and verification results. Leave sign-in to me.
```

[Read the platform guide](INSTALL_FOR_AGENTS.md) · [Raw v0.3.12 instructions](https://raw.githubusercontent.com/Sun-Shun/OpenUsage/v0.3.12/INSTALL_FOR_AGENTS.md)

## From full cards to a mini window

<p align="center">
  <img src="assets/preview-macos.png" width="368" alt="Account cards with usage and reset times">
</p>
<p align="center">
  <img src="assets/mini-grid.png" width="128" alt="Four tools in a two-by-two grid">
  <img src="assets/mini-row.png" width="336" alt="Six tools in a single row">
</p>

Screenshots use sample data. The strip and mini window show each account’s total quota first, then its most constrained limit or local usage.

| Action | Gesture |
| --- | --- |
| Move between displays | Drag the title bar |
| Check usage quickly | Click the title bar for a scrollable strip. Double-click for the mini window. Click either summary to restore |
| Resize any window | Drag the left or right edge for width, the top or bottom for height, or a corner for both |
| Choose a usage period | Right-click a tool in the strip or ring grid (Control-click on Mac) and choose a period or model. Both views remember the choice for each account. Choose Automatic to reset |
| Arrange summaries | The strip and ring grid reflow and remember their sizes separately. Double-click any summary edge to restore automatic layout |
| Reorder cards | Drag the left handle `⋮`. The list scrolls near its edges and saves the order on drop |

## First launch

1. **Check your account.** Open **Settings → Accounts** to see your local Codex plan and masked email. Choose **Sign in** if needed and complete authorization in your browser.
2. **Add another account.** Choose **Add extra account** to sign in to another ChatGPT account separately or select an existing Claude Code profile directory. Removing a Claude Code card leaves its files and login intact.
3. **Find a missing tool.** Tools without usage data are hidden by default. Sign in and use the tool, then refresh and check its visibility in Settings. For Antigravity, check whether `agy usage --json` returns a quota.

For a separate Claude Code work profile, run `CLAUDE_CONFIG_DIR="$HOME/.claude-work" claude auth login` in Bash or Zsh and select `~/.claude-work`. Set the same directory when launching Claude Code for that account.

### Display and refresh

- **Usage** — Choose Used or Remaining in Settings. Both the number and bar follow your choice. Colors track consumption, turning yellow at 80% and red at 90%. Set an optional seven-day USD budget for spend-based tools.
- **Appearance** — Choose Compact or Detailed and one of six themes (Apricot, Jade, Sky, Iris, Rose or Porcelain). Background transparency options are 0%, 15% (default), 30% and 45%. Controls sit on the left on macOS and the right on Linux and Windows.
- **Preferences** — Choose English or 中文, set a 5, 15, 30 or 60 second refresh interval and optionally enable Open at login.

## Manual installation

### Windows x64

Extract the entire `OpenUsage-0.3.12-Windows-x64.zip` archive to a permanent folder and start `OpenUsage.exe`. Keep the adjacent `runtime` and application files together. Python and GTK are included. Windows editor profiles are read from `%APPDATA%`. Enable **Open at login** in Settings to launch automatically for your Windows user. To print usage in PowerShell, run `.\runtime\bin\python.exe main.py --dump` in the extracted folder.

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
# Run inside the extracted source folder
./install.sh
python3 main.py

# Or print a one-shot CLI summary
python3 main.py --dump
```

The Linux installer adds the OpenUsage launcher with the current app icon. Login startup is available in Settings.

### macOS

Download the `macOS-arm64.dmg` asset from [GitHub Releases](https://github.com/Sun-Shun/OpenUsage/releases/tag/v0.3.12), open it in Finder, and drag **OpenUsage** into **Applications**. The preview build bundles Python and GTK and supports Apple Silicon on macOS 15 or later. The preview uses ad hoc signing and has no Apple notarization. If macOS blocks the initial launch, see [Apple's instructions for opening an app from an unidentified developer](https://support.apple.com/en-us/102445).

#### Run from source

```bash
brew install gtk+3 pygobject3
git clone https://github.com/Sun-Shun/OpenUsage.git
cd OpenUsage
./install.sh
open ~/Applications/OpenUsage.app
```

OpenUsage appears near the bottom of the primary display. You can also open it from `~/Applications` in Finder, use the `×` button to quit, and enable **Open at login** in Settings to launch it when you log in. Use `~/.local/bin/usage-dock --dump` for the terminal summary. The launcher uses the matching Homebrew Python and runs from this checkout. Rerun `./install.sh` after moving the checkout or switching Python versions.

Cursor, VS Code extensions, Windsurf, and Kiro also check `~/Library/Application Support` for local data. OpenUsage reads Antigravity quotas with the installed CLI's `agy usage --json` command using its current login. For other tools, the card shows the local records the tool provides, such as session counts, tokens, or costs.

---

<a id="tools"></a>

## Supported tools

| Tool | Local Detection Source | Displayed Data |
| --- | --- | --- |
| **Cursor** | Local login / `state.vscdb` | Current-period API / Auto / Total %, reset countdown, team pooled quota |
| **Codex** | Codex account / local session logs | Available 5-hour and weekly limits with reset countdowns |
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
Choose **Import tool JSON** in Settings or place a `.json` file in `~/.config/usage-dock/feeds/`. OpenUsage reads the supplied usage on refresh. To keep the figures current, write updated data to the installed feed (see [examples/grok.json](examples/grok.json)).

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

## The koi and the open arc

The icon draws on the Chinese wish **日日有余** (*rì rì yǒu yú*), “may you have something left over every day.” Fish (鱼) and surplus (余) share the same sound. The golden arc above the koi traces both a bent fishing rod and a quota meter. Its open ends leave a little room, just like the allowance you want to keep for later.

Usage meters were inspired by [Orca](https://github.com/stablyai/orca).

## License

[MIT](LICENSE)
