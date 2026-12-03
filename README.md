# OpenUsage

English | [简体中文](README.zh-CN.md)

An always-on-top, lightweight desktop usage dock for local AI coding tools on Linux, with presentation and meters aligned with [Orca](https://github.com/stablyai/orca)'s usage design.

![OpenUsage Preview](assets/preview.png)

## Features

- **Unified Meters & Threshold Colors**: Toggle between **Used** and **Remaining** percentages; bar fill follows your choice while colors always reflect consumption (`<80%` green, `80%–89%` yellow, `>=90%` red).
- **Compact & Detailed Views**: Compact mode displays each tool's tightest quota window; click the title bar (or switch in Settings) to expand all quota windows, reset countdowns, and Cursor's team pooled usage (`0.43 / 1,750$`).
- **Auto-Discovery of Local AI Tools**: Automatically scans `usage_dock/providers/*.py` and `~/.config/usage-dock/providers/*.py` on refresh. Tools without usage data can be auto-hidden (`hide_empty`), or toggled individually from the inline Settings panel.
- **Custom 7-Day Budgets**: For pay-as-you-go / spend-based tools (like Claude, Gemini, Cline, Aider), set an optional USD budget in Settings to render a percentage progress bar alongside cost & token counts.
- **Smooth Drag & Resize**:
  - Drag the title bar to move the dock.
  - Drag `⋮` on the left of any card to reorder tools with a live drop indicator.
  - Drag `◢` in the bottom-right corner to resize.
- **Fast Non-Blocking Refresh**: Parallel provider collection with incremental UI updates and configurable refresh intervals (`5s` / `15s` / `30s` / `60s`).

---

## Installation & Quick Start

### 1. System Requirements
Python 3.10+ and GTK3 (`PyGObject`):

```bash
# Ubuntu / Debian
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-secretstorage

# Fedora
sudo dnf install python3-gobject gtk3 python3-secretstorage

# Arch Linux
sudo pacman -S python-gobject gtk3 python-secretstorage
```

### 2. Clone & Run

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

---

## Supported Tools

| Tool | Local Detection Source | Displayed Data |
| --- | --- | --- |
| **Cursor** | Local login / `state.vscdb` | Current-period API / Auto / Total %, reset countdown, team pooled quota |
| **Codex** | `~/.codex/sessions/**/rollout-*.jsonl` | Latest session `5h` / `wk` quota % and reset countdown |
| **Antigravity** | `~/.gemini/antigravity-cli` / `~/.config/antigravity` | Account quota: Gemini `5h` / `wk`, `3p` (Claude/GPT) `5h` / `wk` |
| **Claude Code** | `~/.claude`, local proxy logs / Zhipu plan | Zhipu `5h` / `wk` quota, local proxy `5h` / `7d` cost & tokens, or transcripts |
| **Gemini CLI** | `~/.gemini` | Local proxy `5h` / `7d` cost & tokens |
| **OpenCode** | `~/.local/share/opencode/opencode.db` / `~/.opencode` | Session count, tokens & cost (or proxy fallback) |
| **GitHub Copilot** | `~/.copilot` / `copilot` binary | Installation detection (auto-hidden when empty) |
| **Cline** | VS Code / Cursor `saoudrizwan.claude-dev` / `~/.cline` | `5h` / `7d` cost & tokens from `taskHistory.json` |
| **Roo Code** | VS Code / Cursor `rooveterinaryinc.roo-cline` | `5h` / `7d` cost & tokens from `taskHistory.json` |
| **Kilo Code** | VS Code / Cursor `kilocode.kilo-code` | `5h` / `7d` cost & tokens from `taskHistory.json` |
| **Windsurf** | `~/.codeium/windsurf` / `~/.config/Windsurf` | Cascade local session count |
| **Aider** | `~/.aider*` / `aider` binary | Cost, tokens & count from `~/.aider/analytics.jsonl` |
| **Continue** | `~/.continue` | Local session count |
| **Kiro** | `~/.kiro` / `~/.config/Kiro` | Installation detection |
| **Qwen Code** | `~/.qwen` / `qwen` binary | Local proxy `5h` / `7d` cost & tokens |

---

## Extending OpenUsage

### Option 1: Drop a JSON Feed (No Code)
Place a `.json` file into `~/.config/usage-dock/feeds/` (see [examples/grok.json](examples/grok.json)):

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

## License

[MIT](LICENSE)
