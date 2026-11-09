# ppt-rebuild-animate

给 [Claude Code](https://claude.com/claude-code) 用的中文 PPT 制作 skill：规划并美化答辩 / 比赛 PPT，把 AI 生成的「整图式」或错位的 PPT 拆成可编辑 PPT，按讲稿做点击放映的动画版，再按录音或克隆配音合成「讲到哪块、哪块弹出」的视频。

`SKILL.md` 是 skill 本体（流程、命令、确认点、规则），Claude 在本目录工作时按它执行。

## 四段流程

| 段 | 输入 | 产出 |
|---|---|---|
| A 设计 | 原 PPT 或素材文稿 | 规划单、风格卡、Codex 生成的整页设计稿（子 Agent 审查、逐字核对） |
| B 提取 | A 段设计稿，或乱的 AI 版 PPT | 可编辑 PPT：干净背景 + 原生形状 + 文本框 + 透明切片 + 用户原照片 |
| C 动画版 PPT | B 段成品 + 讲稿（或 PPT 备注） | 每块点一下弹出，或每页点一下依次弹出；动画和转场直接写进 PPTX |
| D 视频 | C 段分组 + 录音（或克隆配音） | 逐帧合成 MP4、字幕、同步自检（每块在开讲 ±0.5 s 内出现） |

每段都有必须停下等用户确认的点（规划单、风格样张、设计稿、分组、时间）。

## 运行环境

- **Windows + WSL**：渲染页面、导出逐块画面、写定时动画要用 Windows 上的 PowerPoint（经 PowerShell COM 调用）。C 段的点击动画版不需要 PowerPoint。
- **ffmpeg**（需带 libass、rubberband）
- **Codex CLI**（A 段设计稿、B 段去字背景与色键对象板）；不用 A/B 段设计稿路线可以不装。
- Python 3.11+ 两个环境：
  ```bash
  python -m venv .venv && .venv/bin/pip install -r requirements.txt                  # 主环境
  python -m venv .venv-voice && .venv-voice/bin/pip install -r requirements-voice.txt  # 配音（只有克隆配音用）
  ```
- 本机路径写进 skill 根目录的 `env.local.sh`（不进 git）：
  ```bash
  PY=/path/to/.venv/bin/python
  VOICE_PY=/path/to/.venv-voice/bin/python
  CODEX=/path/to/codex
  # PS=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
  # FONT_DIR=/mnt/c/Windows/Fonts
  # HF_HUB_OFFLINE=1      # 语音模型下载完后离线运行
  ```
- 语音识别（faster-whisper）和配音（F5-TTS）模型首次运行时下载到 `models/hf/`。

## 用法

```bash
SKILL=/path/to/ppt-rebuild-animate
mkdir -p projects/demo/input && cp $SKILL/templates/project.example.json projects/demo/project.json
cd projects/demo
$SKILL/scripts/run.sh          # 列出全部命令
```

在 Claude Code 里打开本目录，说明要做什么（比如「把 input/答辩.pptx 美化成深色风格」「按讲稿做点击动画版」），Claude 会按 `SKILL.md` 推进，在确认点停下来给你看。

## 目录

```
SKILL.md              skill 本体
reference/            设计规则、出图提示词、动画与过渡、配音、坑；agents/ 子 Agent 指令模板
scripts/              run.sh 统一入口、env.sh、各步骤脚本；ps/ PowerPoint 脚本；voice/ 配音
templates/            project / 规划单 / 风格卡示例
projects/<名字>/      每次创作的项目目录（不进 git）
models/hf/            语音模型缓存（不进 git）
```

## 关于 PowerPoint 自动化

- 只经 `scripts/env.sh` 的 `pps` 调用：文件锁串行，路径转成 Windows 路径。
- 只打开、关闭自己的副本，不强杀 PowerPoint，也不关闭你已打开的演示文稿。
- PowerPoint 的「导出视频」经脚本调用不会启动，所以视频由 `scripts/compose.py` 逐帧合成。

## 致谢

设计规则、出图提示词拼装和色键切图的思路参考了 ppt-master，代码均为重写。

## 许可证

[Apache-2.0](LICENSE)
