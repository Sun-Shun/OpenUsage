# OpenUsage（桌面 AI 用量挂件）

[English](README.md) | 简体中文

挂在 Linux、macOS 和 Windows 桌面上的轻量级本地 AI 工具用量条，界面与交互对齐 [Orca](https://github.com/stablyai/orca) 的 usage 设计。

![OpenUsage 的 macOS 界面](assets/preview-macos.png)

## 图标寓意 · 日日有余

<img src="assets/openusage.png" width="96" alt="暖金弧线下向上游动的杏橙锦鲤">

「鱼」与「余」同音。杏橙色的锦鲤向上游，寓意**日日有余**。上方的金色弧线既像微微弯起的鱼竿，也像记录用量的刻度。弧线留了一道开口，寄托着一个朴素的心愿——忙完一天，仍有余量。

[下载 v0.3.9](https://github.com/Sun-Shun/OpenUsage/releases/tag/v0.3.9) · [给 AI Agent 的安装指南](INSTALL_FOR_AGENTS.md)

可以直接告诉 Agent 「请阅读 https://github.com/Sun-Shun/OpenUsage/blob/v0.3.9/INSTALL_FOR_AGENTS.md ，按我的系统安装 OpenUsage，校验下载文件并确认能否启动。」

## 特性

- **主题配色**　在设置里选择杏橙、青玉、雾蓝、藤紫、蔷薇或瓷白。背景透明度可选 0%、15%（默认）、30% 或 45%，文字和图标保持清晰。窗口按钮在 macOS 左上角，Linux 和 Windows 右上角。

- **统一进度条与配色**。在设置里选择「已用」或「剩余」，数字和条长会一起切换。颜色按消耗计算（`<80%` 主题色、`80%–89%` 黄色、`>=90%` 红色）。
- **标题栏操作**　单击收为与原窗口等宽的横条，双击收为迷你额度圆环，窗口随可见工具和账号数量自动调整。拖动迷你窗右下角，横向调列数，纵向调行数，斜向缩放。也可以在「设置 → 显示设置 → 迷你窗大小」中调整缩放（75% 至 200%）。双击右下角或点「自动」恢复默认比例。单击任一摘要可还原。每个账号优先显示总配额，其次显示余量最少的配额或本地用量。横条放不下时可滚动查看。在设置中选择紧凑或详细模式。
- **多账号显示**。在「设置 → 账号 → 添加额外账号」可以通过浏览器登录 Codex，或添加已配置的 Claude Code 目录（`CLAUDE_CONFIG_DIR`）。Codex 卡片显示实时配额，Claude Code 卡片显示各配置的登录状态和本地会话用量，有本地配额快照时也会显示。移除 Claude Code 卡片会保留原配置和登录。
- **自动识别本地工具**。刷新时扫描内置和 `~/.config/usage-dock/providers/` 中的工具。暂无用量的工具默认隐藏，可在设置中管理各工具的显示状态。
- **自定义 7 天预算进度条**：对于按量计费、没有固定套餐配额的工具（如 Claude、Gemini、Cline、Aider 等），可在设置页直接填写美元预算（`预算$`），自动按「已花费用 / 预算」显示进度条。
- **流畅拖拽与缩放**：
  - 拖动标题栏可移动窗口位置。
  - 按住卡片左侧 `⋮` 可上下拖动排序，其他卡片会自动让位，松手后记住顺序。
  - 拖动右下角 `◢` 可调整窗口大小。
- **并发快速刷新**：多工具并发拉取并增量更新界面，支持在设置页调整 `5秒` / `15秒` / `30秒` / `60秒` 刷新间隔。

首次使用时，在「设置 → 账号」查看本机 Codex 的登录状态。已有登录会显示套餐和掩码邮箱。未登录时，点击「登录本机账号」并在浏览器授权。点击「添加额外账号」可单独登录额外的 ChatGPT 账号，或添加 Claude Code 的另一个配置目录。

如需创建独立的 Claude Code 配置，可运行 `CLAUDE_CONFIG_DIR="$HOME/.claude-work" claude auth login`。完成登录后，在 OpenUsage 中选择 `~/.claude-work`。使用该账号启动 Claude Code 时，指定同一个 `CLAUDE_CONFIG_DIR`。Cursor、Antigravity 等工具沿用各自客户端的登录状态。

---

## 快速安装与运行

在「设置 → 语言」选择中文或 English，切换立即生效，重启后保留选择。旧版升级后默认使用中文。

### Windows x64

将 `OpenUsage-0.3.9-Windows-x64.zip` 完整解压到固定目录，双击 `OpenUsage.exe`。程序自带 Python 和 GTK，请保留同目录的 `runtime` 和应用文件。编辑器配置从 `%APPDATA%` 读取，可在设置里勾选「登录后自动打开」。如需查看命令行摘要，在解压目录打开 PowerShell 并运行 `.\runtime\bin\python.exe main.py --dump`。

### Linux

使用源码压缩包时，解压到固定目录，安装下方依赖后在解压目录执行 `./install.sh`。桌面启动器会从该目录运行程序。
需要 Python 3.10+ 与 GTK3（`PyGObject`）：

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

# 一键安装桌面快捷方式与 usage-dock 命令
./install.sh

# 启动桌面挂件
python3 main.py

# 或仅在终端查看当前读到的用量
python3 main.py --dump
```

运行安装脚本后，Linux 应用菜单里会显示新版 OpenUsage 图标。可在设置中启用「登录后自动打开」。

### macOS

从 [GitHub Releases](https://github.com/Sun-Shun/OpenUsage/releases) 下载名称以 `macOS-arm64.dmg` 结尾的文件，在 Finder 中打开后，将 **OpenUsage** 拖入「应用程序」。预览版支持 macOS 15 或更新版本的 Apple 芯片 Mac，已内置 Python 和 GTK。预览版采用临时签名，尚未通过 Apple 公证。如果 macOS 拦截首次启动，可查看 [Apple 的打开方式](https://support.apple.com/zh-cn/guide/mac-help/mh40616/mac)。

#### 从源码运行

```bash
brew install gtk+3 pygobject3
git clone https://github.com/Sun-Shun/OpenUsage.git
cd OpenUsage
./install.sh
open ~/Applications/OpenUsage.app
```

挂件默认浮在主屏幕底部。也可从 Finder 的 `~/Applications` 打开，点击右上角 `×` 退出，或在设置中勾选「登录后自动打开」。终端用量摘要可用 `~/.local/bin/usage-dock --dump` 查看。启动器使用匹配的 Homebrew Python，并从当前代码目录运行。移动代码目录或更换 Python 版本后，重新运行 `./install.sh`。

Cursor、VS Code 扩展、Windsurf 和 Kiro 也会检测 `~/Library/Application Support` 下的本地数据。Antigravity 使用已安装的 CLI 和当前登录状态，通过 `agy usage --json` 读取账户配额。其他工具根据可用的数据源显示会话数、token 或费用。

---

## 已内置支持的 AI 工具

| 工具 | 自动检测来源 | 显示内容 |
| --- | --- | --- |
| **Cursor** | 本机 Cursor 登录态 / `state.vscdb` | 本周期 API / Auto / 总用量百分比、重置倒计时、团队共享额度 (`0.43 / 1,750$`) |
| **Codex** | `~/.codex/sessions/**/rollout-*.jsonl` | 最新会话的 5h / wk 配额百分比与重置倒计时 |
| **Antigravity** | `agy usage --json` / 本地代理记录 | Gemini 和 Claude/GPT 的 5 小时与每周账户配额，或本地代理用量 |
| **Claude Code** | `~/.claude`、cc-switch 代理记录 / 智谱套餐 | 智谱套餐 5h/wk 配额、本地代理 5h/7d 费用与 token、或会话本地计数 |
| **Gemini CLI** | `~/.gemini` | 本地代理记录的 5h / 7d 费用与 token |
| **OpenCode** | `~/.local/share/opencode/opencode.db` / `~/.opencode` | 会话总数、token 与费用（或代理日志计数） |
| **GitHub Copilot** | Copilot CLI 会话记录 / Copilot Chat 本地记录 | 本地会话数 |
| **Cline** | VS Code / Cursor 等的 Cline 和 Cline 中文扩展 / `~/.cline` | 从 `taskHistory.json` 汇总 5h / 7d 费用与 token |
| **Roo Code** | VS Code / Cursor 等 `rooveterinaryinc.roo-cline` | 从 `taskHistory.json` 汇总 5h / 7d 费用与 token |
| **Kilo Code** | VS Code / Cursor 等 `kilocode.kilo-code` | 从 `taskHistory.json` 汇总 5h / 7d 费用与 token |
| **Windsurf** | `~/.codeium/windsurf` / `~/.config/Windsurf` | Cascade 本地会话计数 |
| **Aider** | `~/.aider*` / `aider` 命令 | 从 `~/.aider/analytics.jsonl` 读取费用、token 与次数 |
| **Continue** | `~/.continue` | 本地会话计数 |
| **Kiro** | `~/.kiro` / `~/.config/Kiro` | 自动检测安装状态 |
| **Qwen Code** | `~/.qwen` / `qwen` 命令 | 本地代理记录的 5h / 7d 费用与 token |

---

## 自定义扩展工具

### 方式一：导入 JSON Feed
在设置中点击「导入工具 JSON」，或把 `.json` 文件放到 `~/.config/usage-dock/feeds/`。刷新时会读取该文件中的用量。要更新数据，可持续写入已导入的文件（样例见 [examples/grok.json](examples/grok.json)）。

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

### 方式二：放一个 Python Provider 模块
复制 [examples/sample_provider.py](examples/sample_provider.py) 到 `~/.config/usage-dock/providers/`，导出 `PROVIDER`（实现 `detect()` 与 `read()`）即可自动接入。

---

## 开发与测试

```bash
python3 -m unittest discover -s tests -v
```

如需重新构建 macOS 安装包，请使用安装了 GTK3 和 `pygobject3` 的 Homebrew Python，并建立可访问 Homebrew Python 包的虚拟环境。

```bash
python3 -m venv --system-site-packages .venv-release
.venv-release/bin/python -m pip install 'pyinstaller>=6.12,<7' certifi
OPENUSAGE_BUILD_PYTHON=.venv-release/bin/python ./packaging/macos/build.sh
```

应用、安装包和 SHA-256 校验文件输出到 `dist/macos/`。

## 开源协议

[MIT](LICENSE)
