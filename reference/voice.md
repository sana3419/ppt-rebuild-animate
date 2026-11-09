# 配音三种方式

| 方式 | 输入 | 命令 | 产出 |
|---|---|---|---|
| 录音 | 完整录音或讲解视频 | `run.sh asr` | 识别 + 讲稿逐句对齐 → `anim/lines_timed.json` |
| 局部改句 | 录音 + 要改的那句 | `run.sh asr` 后 `run.sh voice-patch --old "原句片段" --new "新句。"` | `input/<原名>-改句.wav`，其余时间一秒不动 |
| 整份克隆 | 讲稿 + 一段参考录音 | `run.sh voice-clone --ref 参考.wav --ref-text "参考录音逐字文本"` | `input/配音.wav` + `anim/lines_timed.json`（不用再跑 asr） |

两个配音命令都会把 `project.json` 的 `media` 改成新音频（原值存到 `media_original`），之后直接 `run.sh anim`。

## 模型：F5-TTS
- `F5TTS_v1_Base`（vocos 声码器）；纯 CPU 约 1～1.5 分钟一句，有 NVIDIA 显卡自动用 GPU。
- 某些环境 torchcodec 加载失败：脚本已把 `torchaudio.load` 换成 soundfile 读取。

## 参考录音怎么选
- 同一个人、8～15 s、语调平稳、无背景音乐和回声；改句时最好取目标句附近、语气一致的一段。
- `--ref-text` 必须和录音逐字一致，错字会让合成结果串音。
- `voice-patch` 默认自动取目标句前后相邻、总长 8～15 s 的几句做参考（文字用讲稿原文）；效果不好时用 `--ref 起-止 --ref-text "…"` 指定。

## 整份克隆（`scripts/voice/clone.py`）
- 讲稿每行一句，`# pNN` 是页标记；句间停顿按句末标点（句号 0.45 s、分号 0.35 s、逗号 0.25 s），换页再加 0.6 s。
- 每句单独存 `anim/voice/NNN.wav`；文本、参考、语速、种子不变就复用，改了哪句只重合成哪句。
- 先 `--only 1-5` 合成前几句试听（写到 `anim/voice/试听.wav`），满意再跑整份。
- `--speed` 调语速（0.9 稍慢更清楚），`--seed` 换一种读法。

## 局部改句（`scripts/voice/patch.py`）
1. 在 `lines_timed.json` 里找含 `--old` 的那句，替换区间延到与相邻句的中点。
2. 每个种子 × 语速生成一版（默认 3 × 2 = 6 版），用主环境的识别给每版打分：文字吻合度优先，其次时长接近原句。
3. 选中的一版去首尾静音 → rubberband 伸缩到原句有声时长（音高不变）→ 有声帧响度对齐 → 起点前 30 ms 交叉淡化，句尾淡出落在原句后的静音里。
4. 报告在 `anim/voice/patch/报告.json`：吻合度低于 0.9、伸缩比超出 0.8～1.25 时会提示。新句与原句字数相差太多时听感会变快或变慢，最好让新句和原句长度相近。
