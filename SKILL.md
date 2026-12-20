---
name: ppt-rebuild-animate
description: （适用于任何能读文件、跑命令的编程 Agent）做 / 美化答辩与比赛 PPT（规划 + 统一风格 + Codex 整页设计稿），把设计稿或乱的 AI 版 PPT 拆成可编辑 PPT，按讲稿分块做点击放映的动画版 PPT，再按录音或克隆配音生成「讲到哪块、哪块整体弹出」的视频。
---

# PPT 设计 · 重排 · 讲稿驱动动画视频

在本目录里用 GitHub Copilot（含 Fusion 模式）等编程 Agent 创作即可（Claude Code 也行，入口文件见 `AGENTS.md`）。所有命令在**项目目录**（`projects/<名字>/`）下运行：

```bash
SKILL=<本 skill 根目录的绝对路径>
$SKILL/scripts/run.sh <命令>          # 不带命令列出全部
```
环境：本机的 Python、配音环境、Codex、PowerShell 路径写在 `$SKILL/env.local.sh`（见 README）；外部依赖 ffmpeg、Windows PowerPoint（WSL 调用）、出图后端二选一：Codex CLI（默认），或 `IMG_BACKEND=agent` 由当前 Agent 用自带生图工具（如 Copilot 的 `image_generation`）出图。单个脚本用 `run.sh py 脚本名 参数` 运行。派子 Agent 时把 `SKILL` 的绝对路径写进指令；不支持子 Agent 的就按 `reference/agents/` 的同一份模板逐页自己做。
字体：`run.sh fonts` 检查缺字体，交付前 `run.sh embed-fonts output/xxx.pptx` 另存嵌入字体的副本（见 `reference/fonts.md`）。

四段可单独运行：只要好看的 PPT → A+B；已有乱的 AI 版 PPT 要拆 → B；要现场放映的动画版 → C；要跟录音的视频 → C 的分组 + D。

## 0 新建项目
1. `mkdir -p projects/<英文名>/{input,design/styles,layout,anim/groups,output}`，把原 PPT（或素材文稿）、照片、讲解视频/音频、讲稿（每行一句）放进 `input/`。
2. 复制 `templates/project.example.json` 为 `project.json`，填路径；`order`、`chapters`、`page_number_override` 可在看完讲稿后再填。

## A 段：做 PPT + Codex 出整页设计稿
规则：`reference/design_rules.md`（规划单、风格卡、防白规则、骨架词表、核对）、`reference/image_prompts.md`（提示词怎么拼）。

| 步骤 | 做法 | 产物 |
|---|---|---|
| A0 分支 | 问清「美化」（分页和文字保留）还是「重做」（结构可改），见 design_rules §0 | — |
| A1 规划单 | 美化：`run.sh plan-seed` 取原文得初稿；重做：从素材写。主 Agent 按 design_rules §1/§4 补全每页的标题、听众变化、骨架、视觉重量载体、焦点 → `design/plan.json` | `design/plan.json` |
| ★ 确认点 A1 | 用户确认规划单（页序、标题、每页要放的字） | — |
| A2 风格卡 | 写 2–3 张真正不同的风格卡 `design/styles/<名>.json`（模板 `templates/style.example.json`）；`plan.deck.sample_pages` 选 1–2 张**内页**（不选封面）；`run.sh design samples` | `design/samples/`、`设计稿总览.html` |
| ★ 确认点 A2 | 用户看样张选风格；把选中的风格写进 `deck.style`，选中的样张放进 `deck.style_refs` 作参考图 | — |
| A3 出图 | 先出封面，认可后加进 `deck.style_refs`（内页要延续封面画法，design_rules §3 第 11 条）；再出前 5 页 `run.sh design pages p02,…,p05`，审查通过后再出其余页 | `design/pages/pNN/result.png` |
| A4 审查 + 核对 | 每页派 Agent（`reference/agents/design_review.md`）转写文字并审查 → `design/review/pNN.json`；`run.sh verify-text` 比对规划单；不合格的把 `redo_note` 写进 `design/redo.json` 再 `run.sh design pages` | `design/文字核对.md` |
| ★ 确认点 A3 | 用户看 `设计稿总览.html` 认可；认可的页写进 `design/approved.json`（永不重出） | — |

额度：一页一次出图（失败或退回再加一次）；先 `--dry` 看提示词再真跑；日志出现额度上限脚本自动停，重跑同一命令续上。
**Agent 出图模式**（`IMG_BACKEND=agent`，写进 `env.local.sh`）：`design` / `plate` 只写 `prompt.txt` 和 `refs.txt`（参考图路径）并报「待 Agent 出图」；Agent 按提示词、参考图用生图工具出图，存成同目录 `result.png`，再重跑同一命令，脚本检查尺寸、归档 `vN.png`、切片。B5 的 `run_codex.py` 暂只支持 Codex。

## B 段：提取成可编辑 PPT

### 设计稿项目（A 段出的整页设计稿）
| 步骤 | 做法 | 产物 |
|---|---|---|
| Bd1 定位文字 | `run.sh ocr p02,p03,…`：本地识别设计稿文字，对到规划单原文上（文字只用原文，识别只给位置、字号、颜色） | `design/pages/pNN/ocr.json` |
| Bd2 背景 | `run.sh plate base p02,…`：Codex 以设计稿为参考出去掉文字、卡片、图标、照片的纯背景（每页 1 次）；`base.txt` 写本页额外要求（AI 场景图留在背景里、真实照片去掉换原图） | `design/pages/pNN/base.png` |
| Bd3 对象板 | 有图标、小插图、书法字的页写 `plate.txt`，`run.sh plate plate p04,…`：Codex 出色键板（每页 1 次），自动用 `key_slice.py` 切成透明图 | `layers/pNN/*.png`、`pieces.json` |
| Bd4 排版 | 每页派 Agent（`reference/agents/layout_design.md`）写 `layout/pNN.py`：背景图 + `panel`/`path` 形状 + 文本框 + 切片 + 用 `img_fx.photo` 处理的原照片；已认可且本身可编辑的原页写 `KEEP = True` 原样保留；`run.sh render pNN` 对照设计稿调整 | `layout/pNN.py` |
| Bd5 合成核对 | `project.json` 填 `order` → `run.sh deck`；从成品读出文字逐页对规划单（不缺不多），再整份渲染看一遍 | `output/重排版.pptx` |

去 AI 味（可选，默认不用，design_rules §3b）：背景太假时写 `real.txt` 用 `run.sh plate real pNN` 重拍写实背景；`project.json` 写 `"fx": "plain"` 收掉发光、渐变边和渐变字。
要点：半透明卡片不加 glow（光会透出来发灰），glow 只给不透明焦点卡和线条；照片、截图一律用 `input/` 原图；页眉页码统一按一页基准样式重建。

### 乱 PPT 项目（文本框和模块错位的 AI 版 PPT）
**整页是一张图的 PPT**（AI 生成的整图页）直接转成设计稿项目：`run.sh plan-seed` 取文字（图里的字需人工录入规划单并请用户核对），把每页导出图放成 `design/pages/pNN/result.png`，再走上面 Bd1–Bd5。下表是**文本框型**的路线：

| 步骤 | 做法 | 状态 |
|---|---|---|
| B1 截图 | `run.sh export-slides`：导出原样图 `slides/` 与清空文本框后的底图 `slides_clean/` | 可用 |
| B2 文字 | **文字一律从源头取**：文本框型用 `run.sh py dump_text.py sNN`；整图型转成设计稿项目走 Bd1（见上） | 可用 |
| B3 去字底图 | 文本框型：B1 已得；整图型：转成设计稿项目走 Bd2（Codex 一次去字） | 可用 |
| B4 模块清单 | 写 `modules_data.py` → `run.sh py build_list.py` 生成 `模块清单.html` | 可用（人工/Agent 画框） |
| ★ 确认点 B1 | 用户确认模块清单 | — |
| B5 抠图 | `run.sh py run_codex.py 20 'types:照片,图标,…'`；实心形状不送 Codex，审查通过的永不重生成，遇额度上限即停（整图型也可转成设计稿项目，用 Bd3 每页一张色键对象板） | 可用 |
| B6 审查 | 按页派 Agent（`reference/agents/extract_review.md`），`run.sh py summarize.py` 汇总为重画/原生形状清单 | 可用 |
| B7 排版 | 按页派 Agent（`reference/agents/layout.md`）写 `layout/sNN.py`，`run.sh render sNN` 对比调整 | 可用 |
| B8 终审 | 3 个 Agent 分页终审 + 1 个 Agent 出错字清单 `错字校对清单.md` | 可用 |
| ★ 确认点 B2 | 用户确认错字清单 → 批量替换 → `run.sh deck` | — |

## C 段：动画版 PPT（点击触发，现场放映）
| 步骤 | 命令 | 产物 |
|---|---|---|
| C1 讲稿 | 讲稿在 PPT 备注里：`run.sh script-from-notes`；否则把讲稿按页写进 `input/讲稿.txt`（`# pNN` 下每行一句） | `input/讲稿.txt` |
| C2 分组 | `project.json` 填 `order`、`chapters`；按页派 Agent（`reference/agents/grouping.md`）写 `anim/groups/pNN.json`；`run.sh confirm` | `anim/分组确认.html` |
| ★ 确认点 C1 | 用户确认分组、出场顺序、效果 | — |
| C3 出动画版 | `run.sh anim-ppt`：每块合成一个组合（Bnn），动画与转场直接写进 PPTX（`pptx_timing.py`，不经 PowerPoint）——每块点一下弹出；`anim-ppt --chain`：每页点一下，本页各块依次自动弹出；同章节推入、跨章节缩放 | `output/动画版-点击.pptx` / `动画版-连播.pptx` |

原样保留的页（布局写 `KEEP = True`）不拆块，随翻页整页出现。

## D 段：视频 + 配音
| 步骤 | 命令 | 产物 |
|---|---|---|
| D1 配音 | 已有录音：`run.sh asr`；录音里改一句：`run.sh voice-patch`；改稿（删字、换句、插段、页间停顿）：`run.sh voice-edit`；没有录音：`run.sh voice-clone`（见 `reference/voice.md`）。克隆前先确认配音环境用的是显卡还是 CPU | `anim/lines_timed.json` |
| D2 分组 | 复用 C2 的分组；`run.sh confirm` 会显示每块开讲时间 | `anim/分组确认.html` |
| ★ 确认点 D1 | 用户确认时间对得上 | — |
| D3 出片 | `run.sh anim`（分组底稿→时间表→逐块画面→定时动画版PPT→逐帧合成→音频→字幕→自检） | `output/动画版.mp4`、`动画版-字幕.mp4`、`动画版.pptx`、`字幕.srt` |
| 微调 | 改效果/过渡参数后：`run.sh compose-only` | — |

画面时机：块比触发句提前 `project.json` 的 `lead` 秒（默认 0.2；老师嫌「声音先出、画面后出」就调到 0.5～0.8）；翻到新页、讲稿开讲时第一块必须已在，不出现「空白页配声音」。
新增页（如结尾致谢页）：`order` 里写原稿没有的页号（如 `s16`），配上 `layout/s16.py`，会自动补空白页再按布局画；没有动画块的页随翻页整页出现。
自检标准：每块在开讲 ±0.5 s 内完整出现（`verify2.py`）；再抽帧看过渡、字幕，以及有没有长时间只有字幕没有画面。

## 规则（务必遵守）
1. 确认点必须停下等用户；其余自动推进，每阶段一两句话汇报。
2. 内页不许「白而平」：每个内容页必须有视觉重量载体（design_rules §3）。
3. 文字永远从源头取（规划单 / 文本框 / OCR+人工校对）；设计稿上的字只用来核对，截图录入的字必须列给用户核对。
4. 出图只生成不审查；审查一律由 Agent（子 Agent 或你自己按模板）做，Fusion 下可让另一个模型审；已认可 / 审查通过的永不重生成。
5. 底板与上面的字必须同一块同时出现；翻页后只露背景、标题条、页码。
6. 页序以讲稿与印刷页码为准，不信文件顺序。
7. 调 PowerPoint 只经 `env.sh` 的 `pps`（加锁串行）；不强杀 PowerPoint、不关闭用户的文件；`pkill -f` 会杀到自己。

细节：`reference/workflow.md`（乱 PPT 路线与 D 段全流程）、`reference/gotchas.md`（坑）、`reference/effects.md`（动画与过渡）、`reference/voice.md`（配音三种方式）、`reference/design_rules.md`、`reference/image_prompts.md`。
