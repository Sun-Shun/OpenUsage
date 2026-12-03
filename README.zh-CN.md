# OpenUsage（桌面 AI 用量挂件）

[English](README.md) | 简体中文

挂在 Linux 桌面上的轻量级本地 AI 工具用量条，界面与交互对齐 [Orca](https://github.com/stablyai/orca) 的 usage 设计。

![OpenUsage 界面预览](assets/preview.png)

## 特性

- **统一进度条与配色**：数字可选 **已用** 或 **剩余**，条长随选项联动；颜色始终按消耗计算（`<80%` 绿色、`80%–89%` 黄色、`>=90%` 红色）。
- **紧凑 / 详细切换**：紧凑模式只显示每个工具最紧的一档窗口；点击标题「用量」或在设置里切到详细模式，即可展开全部窗口（含重置倒计时、Cursor 团队共享额度 `0.43 / 1,750$` 等）。
- **自动识别本地工具**：内置扫描 `usage_dock/providers/*.py` 与 `~/.config/usage-dock/providers/*.py`，检测到本机已安装的工具后自动接入；支持自动隐藏无用量工具，也可在设置页一键开关显隐。
- **自定义 7 天预算进度条**：对于按量计费、没有固定套餐配额的工具（如 Claude、Gemini、Cline、Aider 等），可在设置页直接填写美元预算（`预算$`），自动按「已花费用 / 预算」显示进度条。
- **流畅拖拽与缩放**：
  - 拖动标题栏可移动窗口位置。
  - 按住卡片左侧 `⋮` 可上下拖动排序（带插入指示线），松手自动记住顺序。
  - 拖动右下角 `◢` 可调整窗口大小。
- **并发快速刷新**：多工具并发拉取并增量更新界面，支持在设置页调整 `5秒` / `15秒` / `30秒` / `60秒` 刷新间隔。

---

## 快速安装与运行（Linux 桌面）

### 1. 环境依赖
需要 Python 3.10+ 与 GTK3（`PyGObject`）：

```bash
# Ubuntu / Debian
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-secretstorage

# Fedora
sudo dnf install python3-gobject gtk3 python3-secretstorage

# Arch Linux
sudo pacman -S python-gobject gtk3 python-secretstorage
```

### 2. 下载与运行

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

---

## 已内置支持的 AI 工具

| 工具 | 自动检测来源 | 显示内容 |
| --- | --- | --- |
| **Cursor** | 本机 Cursor 登录态 / `state.vscdb` | 本周期 API / Auto / 总用量百分比、重置倒计时、团队共享额度 (`0.43 / 1,750$`) |
| **Codex** | `~/.codex/sessions/**/rollout-*.jsonl` | 最新会话的 5h / wk 配额百分比与重置倒计时 |
| **Antigravity** | `~/.gemini/antigravity-cli` / `~/.config/antigravity` | 账户额度：Gemini 5h / 每周、`3p`（第三方 Claude/GPT）5h / 每周 |
| **Claude Code** | `~/.claude`、cc-switch 代理记录 / 智谱套餐 | 智谱套餐 5h/wk 配额、本地代理 5h/7d 费用与 token、或会话本地计数 |
| **Gemini CLI** | `~/.gemini` | 本地代理记录的 5h / 7d 费用与 token |
| **OpenCode** | `~/.local/share/opencode/opencode.db` / `~/.opencode` | 会话总数、token 与费用（或代理日志计数） |
| **GitHub Copilot** | `~/.copilot` / `copilot` 命令 | 自动检测安装状态（无用量时可自动隐藏） |
| **Cline** | VS Code / Cursor 等 `saoudrizwan.claude-dev` / `~/.cline` | 从 `taskHistory.json` 汇总 5h / 7d 费用与 token |
| **Roo Code** | VS Code / Cursor 等 `rooveterinaryinc.roo-cline` | 从 `taskHistory.json` 汇总 5h / 7d 费用与 token |
| **Kilo Code** | VS Code / Cursor 等 `kilocode.kilo-code` | 从 `taskHistory.json` 汇总 5h / 7d 费用与 token |
| **Windsurf** | `~/.codeium/windsurf` / `~/.config/Windsurf` | Cascade 本地会话计数 |
| **Aider** | `~/.aider*` / `aider` 命令 | 从 `~/.aider/analytics.jsonl` 读取费用、token 与次数 |
| **Continue** | `~/.continue` | 本地会话计数 |
| **Kiro** | `~/.kiro` / `~/.config/Kiro` | 自动检测安装状态 |
| **Qwen Code** | `~/.qwen` / `qwen` 命令 | 本地代理记录的 5h / 7d 费用与 token |

---

## 自定义扩展工具

### 方式一：放一个 JSON Feed（无需写代码）
把 JSON 文件放到 `~/.config/usage-dock/feeds/`，下一次刷新自动出现（样例见 [examples/grok.json](examples/grok.json)）：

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

## 开源协议

[MIT](LICENSE)
