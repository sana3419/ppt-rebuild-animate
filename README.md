# ppt-rebuild-animate

一个中文 PPT 制作 skill，给能读文件、能跑命令的编程 Agent 用（GitHub Copilot / Fusion、Claude Code、Codex CLI、Cursor、Gemini CLI 等）：把一份普通 PPT 美化成统一风格，拆成**可编辑**的 PPT，再按讲稿做成「讲到哪块、哪块弹出」的动画版和配音视频。

![按讲稿逐块弹出](docs/demo/animation.gif)

<sub>示例项目 `examples/campus-power`（虚构的「校园用电实时监测平台」答辩）第 2 页：讲到哪条，哪张卡整体弹出；三条讲完，目标块和结论条一起出来。</sub>

## 功能

![原稿 → 设计稿 → 可编辑 PPT](docs/demo/before-after.jpg)

| 段 | 做什么 | 需要你确认 |
|---|---|---|
| **A 设计** | 按原稿写规划单（每页的论点、骨架、视觉重心、焦点），出 2–3 种风格样张，选定后用 Codex 生成整页设计稿；子 Agent 审查，逐字核对文字 | 规划单、风格、设计稿 |
| **B 提取** | 识别设计稿上文字的位置，Codex 去字出干净背景、切出图标，再用原生形状 + 文本框重建，照片换回你的原图 | — |
| **C 动画版 PPT** | 按讲稿把每页分成「讲述块」，写进 PPTX：每块点一下弹出，或每页点一下依次弹出 | 分组和出场顺序 |
| **D 视频** | 按录音或克隆配音合成视频：画面先于声音出现，带转场和字幕，并自动检查对时 | 时间 |

四段可以单独用：只要好看的 PPT 跑 A+B；手上已有乱的 AI 版 PPT 跑 B；只要现场放映的动画跑 C；要讲解视频再加 D。

**A 段：内页要延续封面。** 最常见的毛病是封面很满、内页退化成浅底卡片（下图中间就是示例的第一版）。规则来自 31 份国赛金奖、挑战杯、互联网+ PPT 的归纳：封面认可后作为风格参考图，每个内页用同一画法的场景，页眉统一，页底一条结论条，关键数字放大。

![封面 → 内页](docs/demo/continuity.jpg)

**B 段：拆出来是真的可编辑。** 功能图右栏不是截图，是 PowerPoint 里的原生对象：卡片和色带是形状，文字是文本框（逐字取自原稿，不靠识别），图标是透明切片，背景是去了字的整图。

**C 段：按讲稿分块。** 同色是同一块（底板、字、图标一起出现，不会先出空框），数字是第几下出现。分组确认后一条命令写出动画版 PPT，不用打开 PowerPoint 手动加动画。

![分组图](docs/demo/grouping.jpg)

**D 段：配音视频。**
- 有录音：识别后与讲稿逐句对齐，每块在开讲前出现（提前量可调），自动检查对时。
- 录音里说错一句：用讲者自己的声音生成新句，等长替换，其余时间不动。
- 讲稿要改（删几个字、换说法、加一段、加页）：克隆新句插进原录音，时间轴重新对齐，画面跟着走。
- 没有录音：一段 10 秒左右的参考录音 + 讲稿，逐句克隆出整份配音。

## 安装

### 1. 系统依赖

| 依赖 | 用途 | 必需 |
|---|---|---|
| Windows + WSL | 渲染页面、导出逐块画面要用 Windows 上的 PowerPoint（经 PowerShell 调用） | A、B、D 段；只做 C 段可不用 |
| ffmpeg（带 libass、rubberband） | 合成视频、字幕、音频处理 | D 段 |
| Codex CLI，或 `IMG_BACKEND=agent`（Agent 自带生图工具，如 Copilot 的 `image_generation`） | 生成设计稿、去字背景、图标切片 | A、B 段 |
| Python 3.11+ | 全部脚本 | 是 |

### 2. 主环境

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 3. 配音环境（只有克隆配音、改稿时需要）

配音用 F5-TTS，按机器选一种：

| 方案 | 安装 | 速度（每句） |
|---|---|---|
| CPU | `python -m venv .venv-voice && .venv-voice/bin/pip install -r requirements-voice.txt` | 30–60 秒 |
| NVIDIA 显卡 | 先按 [PyTorch 官网](https://pytorch.org/get-started/locally/) 选对应 CUDA 版本装 `torch` `torchaudio`，再 `pip install -r requirements-voice.txt`；用 uv 可一步：`uv pip install -r requirements-voice.txt --torch-backend auto` | 几秒 |

脚本自动检测：有可用显卡就用显卡，否则用 CPU。查看当前环境用的是哪种：

```bash
.venv-voice/bin/python -c "import torch; print(torch.cuda.is_available())"
```

改稿、整份克隆要生成几十句时，CPU 方案可能要一两个小时，开工前先确认。

### 4. 本机配置

本机路径写进 skill 根目录的 `env.local.sh`（不进 git），没写的用默认值：

```bash
PY=/path/to/.venv/bin/python
VOICE_PY=/path/to/.venv-voice/bin/python
CODEX=/path/to/codex
# PS=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
# FONT_DIR=/mnt/c/Windows/Fonts
# HF_HUB_OFFLINE=1      # 语音模型下载完后离线运行
```

### 5. 字体（可选）

装几款粗黑体（如 HarmonyOS Sans、OPPOSans、阿里巴巴普惠体），重建版的字形才能和设计稿对上。推荐清单和授权见 [`reference/fonts.md`](reference/fonts.md)；仓库不附带字体文件。

### 6. 模型

语音识别（faster-whisper）和配音（F5-TTS）模型首次运行时自动下载到 `models/hf/`。

## 使用

```bash
mkdir -p projects/my-deck/input && cp templates/project.example.json projects/my-deck/project.json
```

把原 PPT（讲稿写在备注里，或单独放 `input/讲稿.txt`）放进 `projects/my-deck/input/`，在本目录打开 Agent，说要做什么，例如「把 input 里的 PPT 美化成可编辑版，再按备注做动画」。Agent 读 `SKILL.md`（Copilot、Codex 等读 `AGENTS.md`，Claude Code 读 `CLAUDE.md`，都指向它）按步骤推进，在确认点停下来给你看。逐页审查 / 排版 / 分组这几步，支持子 Agent 的并行派发，不支持的按同一份模板逐页做。

命令都在项目目录下经 `scripts/run.sh` 运行，不带参数列出全部。常用的：

| 命令 | 作用 |
|---|---|
| `run.sh plan-seed` / `design samples` / `design pages` | A 段：规划单初稿、风格样张、整页设计稿 |
| `run.sh ocr` / `plate base\|plate` / `render pNN` / `deck` | B 段：文字定位、去字背景与切图、单页渲染、合成整份 |
| `run.sh script-from-notes` / `confirm` / `anim-ppt [--chain]` | C 段：讲稿、分组确认页、动画版 PPT |
| `run.sh asr` / `voice-patch` / `voice-edit` / `voice-clone` / `anim` | D 段：对齐录音、改一句、改稿、整份克隆、出视频 |
| `run.sh fonts` / `embed-fonts 文件.pptx` | 检查缺的字体、另存嵌入字体的副本 |

示例项目 [`examples/campus-power`](examples/campus-power) 带着原稿、讲稿、规划单、风格卡、每页布局和分组，可以对照着看每一步写了什么。

## 目录

```
SKILL.md              skill 本体：流程、命令、确认点、规则
AGENTS.md / CLAUDE.md 各家 Agent 的入口说明，都指向 SKILL.md
reference/            设计规则、出图提示词、字体、动画与过渡、配音、坑；agents/ 子 Agent 指令模板
scripts/              run.sh 统一入口和各步骤脚本；ps/ PowerPoint 脚本；voice/ 配音
templates/            project / 规划单 / 风格卡模板
examples/             示例项目
docs/demo/            README 用的演示图
```

## 说明

- **PowerPoint 自动化**：只经 `scripts/env.sh` 的 `pps` 调用，文件锁串行，只开关自己的副本，不强杀 PowerPoint，也不关闭你已打开的演示文稿。PowerPoint 的「导出视频」经脚本调用不会启动，所以视频由 `scripts/compose.py` 逐帧合成。
- **模型许可**：F5-TTS 的预训练模型是 CC-BY-NC 许可，克隆配音只能非商用。

## 致谢

设计规则、出图提示词拼装和色键切图的思路参考了 ppt-master，代码均为重写。

## 许可证

[Apache-2.0](LICENSE)
