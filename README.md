# ppt-rebuild-animate

一个中文 PPT 制作 skill，给能读文件、能跑命令的编程 Agent 用（Claude Code、Codex CLI、Cursor、Gemini CLI 等）：把一份普通 PPT 美化成统一风格，拆成**可编辑**的 PPT，再按讲稿做成「讲到哪块、哪块弹出」的动画版和配音视频。

![按讲稿逐块弹出](docs/demo/animation.gif)

<sub>示例项目 `examples/campus-power`（虚构的「校园用电实时监测平台」答辩）第 2 页：讲到哪条，哪张卡整体弹出；三条讲完，连线和目标大卡一起出来。</sub>

## 它做了什么

![原稿 → 设计稿 → 可编辑 PPT](docs/demo/before-after.jpg)

| 段 | 做什么 | 你要确认的 |
|---|---|---|
| **A 设计** | 按原稿写规划单（每页的论点、骨架、视觉重心、焦点），出 2–3 种风格样张，选定后用 Codex 生成整页设计稿；子 Agent 审查，逐字核对文字 | 规划单、风格、设计稿 |
| **B 提取** | 识别设计稿上文字的位置，Codex 去字出干净背景、切出图标，再用原生形状 + 文本框重建，照片换回你的原图 | — |
| **C 动画版 PPT** | 按讲稿把每页分成「讲述块」，写进 PPTX：每块点一下弹出，或每页点一下依次弹出 | 分组和出场顺序 |
| **D 视频** | 按录音（或克隆配音）合成视频：每块在开讲那一刻弹出，带转场和字幕，并自动检查对时 | 时间 |

四段可以单独用：只要好看的 PPT 跑 A+B；手上已有乱的 AI 版 PPT 跑 B；只要现场放映的动画跑 C。

### A 段：内页要延续封面

![封面 → 内页](docs/demo/continuity.jpg)

最常见的毛病是封面很满、内页退化成浅底卡片（中间那张就是示例的第一版）。skill 的规则来自 31 份国赛金奖、挑战杯、互联网+ PPT 的归纳：封面认可后作为风格参考图，每个内页用同一画法的场景（只换主体），页眉统一，页底一条结论条，关键数字放大。

### B 段：拆出来是真的可编辑

上图右栏不是截图，是 PowerPoint 里的原生对象：卡片和色带是形状，文字是文本框（逐字取自原稿，不靠识别），图标是透明切片，背景是去了字的整图。和中栏的设计稿几乎看不出差别。

### C 段：按讲稿分块

![分组图](docs/demo/grouping.jpg)

同色是同一块（底板、字、图标一起出现，不会先出空框），数字是第几下出现。分组确认后一条命令写出动画版 PPT，不需要打开 PowerPoint 手动加动画。

### D 段：配音视频

- 有录音：识别后与讲稿逐句对齐，每块在开讲 ±0.5 s 内出现（自动检查）。
- 录音里说错一句：用讲者自己的声音生成新句，等长替换，其余时间一秒不动。
- 没有录音：一段 10 秒左右的参考录音 + 讲稿，逐句克隆出整份配音。

## 快速开始

```bash
git clone https://github.com/sana3419/ppt-rebuild-animate && cd ppt-rebuild-animate
python -m venv .venv && .venv/bin/pip install -r requirements.txt
echo "PY=$PWD/.venv/bin/python" > env.local.sh          # 本机路径，见下方「运行环境」
mkdir -p projects/my-deck/input && cp templates/project.example.json projects/my-deck/project.json
```

把原 PPT 放进 `projects/my-deck/input/`，在本目录打开你的 Agent，说「把 input 里的 PPT 美化成可编辑版，再按备注做动画」。Agent 会读 `SKILL.md`（Codex 等读 `AGENTS.md`，Claude Code 读 `CLAUDE.md`，都指向它）按步骤推进，在确认点停下来给你看。`scripts/run.sh` 不带参数会列出全部命令。

流程里「逐页审查 / 排版 / 分组」这几步，支持子 Agent 的会并行派发，不支持的按同一份指令模板逐页做，结果一样，只是慢一些。

示例项目 [`examples/campus-power`](examples/campus-power) 带着原稿、讲稿、规划单、风格卡、每页布局和分组，可以对照着看每一步写了什么。

## 运行环境

- **Windows + WSL**：渲染页面、导出逐块画面要用 Windows 上的 PowerPoint（经 PowerShell 调用）。只做 C 段点击动画版不需要 PowerPoint。
- **ffmpeg**（需带 libass、rubberband）。
- **Codex CLI**：A 段设计稿、B 段去字背景和图标切片用它生成图片。
- Python 3.11+；配音另建一个环境：`pip install -r requirements-voice.txt`（F5-TTS）。
- 本机路径写进 skill 根目录的 `env.local.sh`（不进 git）：
  ```bash
  PY=/path/to/.venv/bin/python
  VOICE_PY=/path/to/.venv-voice/bin/python
  CODEX=/path/to/codex
  # PS=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
  # FONT_DIR=/mnt/c/Windows/Fonts
  # HF_HUB_OFFLINE=1      # 语音模型下载完后离线运行
  ```
- **字体**：装几款粗黑体（如 HarmonyOS Sans、OPPOSans、阿里巴巴普惠体），重建版才能和设计稿的字形对上；`run.sh fonts` 检查缺哪些，`run.sh embed-fonts` 另存嵌入字体的副本，换电脑放映不丢字。推荐清单和授权见 [`reference/fonts.md`](reference/fonts.md)。仓库不附带字体文件。
- 语音识别（faster-whisper）和配音（F5-TTS）模型首次运行时下载到 `models/hf/`。F5-TTS 的预训练模型是 CC-BY-NC 许可，克隆配音只能非商用。

## 目录

```
SKILL.md              skill 本体：流程、命令、确认点、规则
AGENTS.md / CLAUDE.md 各家 Agent 的入口说明，都指向 SKILL.md
reference/            设计规则（含 31 份比赛级 PPT 归纳的做法）、出图提示词、字体、动画与过渡、配音、坑；agents/ 子 Agent 指令模板
scripts/              run.sh 统一入口和各步骤脚本；ps/ PowerPoint 脚本；voice/ 配音
templates/            project / 规划单 / 风格卡模板
examples/             示例项目
docs/demo/            README 用的演示图
```

## 关于 PowerPoint 自动化

只经 `scripts/env.sh` 的 `pps` 调用：文件锁串行，只开关自己的副本，不强杀 PowerPoint，也不关闭你已打开的演示文稿。PowerPoint 的「导出视频」经脚本调用不会启动，所以视频由 `scripts/compose.py` 逐帧合成。

## 致谢

设计规则、出图提示词拼装和色键切图的思路参考了 ppt-master，代码均为重写。

## 许可证

[Apache-2.0](LICENSE)
