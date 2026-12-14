<div align="center">
  <img src="assets/openusage.png" width="80" alt="OpenUsage">
  <h1>OpenUsage</h1>
  <p>桌面 AI 用量挂件</p>
  <p><a href="README.md">English</a> | 简体中文</p>
</div>

在桌面上同时查看 Codex、Claude Code、Antigravity 等工具的用量。看一眼就知道哪个账号还有额度、多久后重置。

**[v0.3.12 预览版](https://github.com/Sun-Shun/OpenUsage/releases/tag/v0.3.12)** · [让 Agent 安装](#agent) · [支持的工具](#tools) · [SHA-256](https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.12/SHA256SUMS)

| 平台 | 下载 | 安装方式 |
| --- | --- | --- |
| macOS 15+ · Apple Silicon | [DMG](https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.12/OpenUsage-0.3.12-macOS-arm64.dmg) | 将 OpenUsage 拖入「应用程序」。[签名说明](#macos) |
| Windows x64 | [ZIP](https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.12/OpenUsage-0.3.12-Windows-x64.zip) | 完整解压后运行 `OpenUsage.exe` |
| Linux | [源码包](https://github.com/Sun-Shun/OpenUsage/releases/download/v0.3.12/OpenUsage-0.3.12-linux-source.tar.gz) | 安装[系统依赖](#linux)，在解压目录运行 `./install.sh` |

<a id="agent"></a>

## 让 AI Agent 安装或升级

将下面整段复制给能操作本机终端的 Agent。

```text
请阅读 OpenUsage v0.3.12 的安装指南
https://raw.githubusercontent.com/Sun-Shun/OpenUsage/v0.3.12/INSTALL_FOR_AGENTS.md
检测我的操作系统、CPU 架构和已有安装，按指南为当前用户安装或升级。
校验 SHA-256，升级时保留配置和旧版备份。系统不兼容或校验失败时请停止。
确认能否打开挂件和设置页，告诉我版本、安装位置和验证结果。账号登录由我完成。
```

[查看安装与系统适配指南](INSTALL_FOR_AGENTS.md) · [v0.3.12 纯文本原文](https://raw.githubusercontent.com/Sun-Shun/OpenUsage/v0.3.12/INSTALL_FOR_AGENTS.md)

## 从完整卡片到迷你窗

<p align="center">
  <img src="assets/preview-macos.png" width="368" alt="完整卡片显示不同账号的用量和重置时间">
</p>
<p align="center">
  <img src="assets/mini-grid.png" width="128" alt="四个工具排成两行两列">
  <img src="assets/mini-row.png" width="336" alt="六个工具排成一行">
</p>

截图使用示例数据。横条和迷你窗优先显示每个账号的总配额，其次是余量最少的配额或本地用量。

| 想做什么 | 操作 |
| --- | --- |
| 移动或跨屏 | 拖动标题栏 |
| 快速查看 | 单击标题栏收为横条，滚动查看更多。双击标题栏切换迷你窗，单击摘要还原 |
| 调整窗口 | 左右边只调宽度，上下边只调高度。拖动任一角同时调整宽高 |
| 选择用量 | 在横条或圆环上右键点击工具（Mac 也可按住 Control 单击），选择周期或模型。两个视图按账号共用选择，选「自动选择」恢复默认 |
| 排列小窗口 | 横条和迷你圆环会根据窗口比例调整行列，分别记住尺寸。双击小窗口任一边缘恢复自动布局 |
| 调整工具顺序 | 拖动卡片左侧的 `⋮`，靠近边缘自动滚动，松手保存顺序 |

## 首次使用

1. **检查账号**。打开「设置 → 账号」，查看本机 Codex 的套餐和掩码邮箱。未登录时点「登录本机账号」，在浏览器中完成授权。
2. **添加额外账号**。选择「添加额外账号」，用独立配置登录另一个 ChatGPT 账号，或选择已有的 Claude Code 配置目录。移除 Claude Code 卡片会保留原目录和登录状态。
3. **检查缺少的工具**。暂无用量的工具默认隐藏。先在对应客户端登录并使用一次，再刷新并检查设置中的可见性。Antigravity 可用 `agy usage --json` 检查 CLI 是否返回配额。

要单独配置 Claude Code 工作账号，可在 Bash 或 Zsh 运行 `CLAUDE_CONFIG_DIR="$HOME/.claude-work" claude auth login`，然后选择 `~/.claude-work`。使用这个账号时，启动 Claude Code 也需指定同一目录。

### 显示与刷新

- **用量**　在设置中切换「已用」或「剩余」，数字和条长同步变化。颜色始终按已用比例计算，达到 80% 变黄，达到 90% 变红。按量计费的工具可设置 7 天美元预算。
- **外观**　可选紧凑或详细模式，以及杏橙、青玉、雾蓝、藤紫、蔷薇、瓷白六种主题。背景透明度可选 0%、15%（默认）、30% 或 45%。macOS 的按钮在左上角，Linux 和 Windows 在右上角。
- **偏好**　支持中文和 English，刷新间隔可选 5、15、30 或 60 秒。可在设置中启用「登录后自动打开」。

## 手动安装

### Windows x64

将 `OpenUsage-0.3.12-Windows-x64.zip` 完整解压到固定目录，双击 `OpenUsage.exe`。程序自带 Python 和 GTK，请保留同目录的 `runtime` 和应用文件。编辑器配置从 `%APPDATA%` 读取，可在设置里勾选「登录后自动打开」。如需查看命令行摘要，在解压目录打开 PowerShell 并运行 `.\runtime\bin\python.exe main.py --dump`。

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
# 在解压后的源码目录中运行
./install.sh
python3 main.py

# 或仅在终端查看当前读到的用量
python3 main.py --dump
```

运行安装脚本后，Linux 应用菜单里会显示新版 OpenUsage 图标。可在设置中启用「登录后自动打开」。

### macOS

从 [GitHub Releases](https://github.com/Sun-Shun/OpenUsage/releases/tag/v0.3.12) 下载名称以 `macOS-arm64.dmg` 结尾的文件，在 Finder 中打开后，将 **OpenUsage** 拖入「应用程序」。预览版支持 macOS 15 或更新版本的 Apple 芯片 Mac，已内置 Python 和 GTK。预览版采用临时签名，尚未通过 Apple 公证。如果 macOS 拦截首次启动，可查看 [Apple 的打开方式](https://support.apple.com/zh-cn/guide/mac-help/mh40616/mac)。

#### 从源码运行

```bash
brew install gtk+3 pygobject3
git clone https://github.com/Sun-Shun/OpenUsage.git
cd OpenUsage
./install.sh
open ~/Applications/OpenUsage.app
```

挂件默认浮在主屏幕底部。也可从 Finder 的 `~/Applications` 打开，点击左上角红色按钮退出，或在设置中勾选「登录后自动打开」。终端用量摘要可用 `~/.local/bin/usage-dock --dump` 查看。启动器使用匹配的 Homebrew Python，并从当前代码目录运行。移动代码目录或更换 Python 版本后，重新运行 `./install.sh`。

Cursor、VS Code 扩展、Windsurf 和 Kiro 也会检测 `~/Library/Application Support` 下的本地数据。Antigravity 使用已安装的 CLI 和当前登录状态，通过 `agy usage --json` 读取账户配额。其他工具根据可用的数据源显示会话数、token 或费用。

---

<a id="tools"></a>

## 支持的工具

| 工具 | 自动检测来源 | 显示内容 |
| --- | --- | --- |
| **Cursor** | 本机 Cursor 登录态 / `state.vscdb` | 本周期 API / Auto / 总用量百分比、重置倒计时、团队共享额度 (`0.43 / 1,750$`) |
| **Codex** | Codex 账号 / 本地会话记录 | 可用的 5 小时与每周配额、重置倒计时 |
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

## 图标寓意 · 日日有余

「鱼」与「余」同音。杏橙色的锦鲤向上游，寓意**日日有余**。上方的金色弧线既像微微弯起的鱼竿，也像记录用量的刻度。弧线留了一道开口，寄托着一个朴素的心愿——忙完一天，仍有余量。

用量展示参考了 [Orca](https://github.com/stablyai/orca)。

## 开源协议

[MIT](LICENSE)
