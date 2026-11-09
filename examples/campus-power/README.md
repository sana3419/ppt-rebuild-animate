# 示例：校园用电实时监测平台（虚构）

一份 5 页的普通答辩 PPT，从原稿走到可编辑美化版和动画版。这里只放各步「人或 Agent 写的东西」，Codex 生成的图片（设计稿、背景、切片）不随仓库发布，重跑对应命令会重新生成。

| 文件 | 哪一步 | 内容 |
|---|---|---|
| `input/原稿.pptx` | 输入 | 白底项目符号的普通 PPT，讲稿写在备注里 |
| `input/讲稿.txt` | C1 | `run.sh script-from-notes` 从备注生成，`# pNN` 是页标记 |
| `design/plan.json` | A1 | 规划单：`run.sh plan-seed` 取原文，再补每页的论点变化、骨架、视觉重心、焦点 |
| `design/styles/*.json` | A2 | 两张风格卡；选了 `ink-green`，并改成「每页延续封面的场景画法」 |
| `design/pages/pNN/base.txt`、`plate.txt` | Bd2、Bd3 | 去字背景要保留什么、对象板要切哪些图标 |
| `layout/pNN.py` | Bd4 | 每页的可编辑重建：背景图 + 形状 + 文本框 + 切片（5 个子 Agent 并行写） |
| `anim/groups/pNN.json` | C2 | 讲述块分组：每块包含哪些元素、哪句讲稿触发、什么效果 |

## 重跑

```bash
cp -r examples/campus-power projects/campus-power && cd projects/campus-power
SKILL=$(cd ../.. && pwd)
$SKILL/scripts/run.sh design samples      # 两张风格样张（2 次 Codex）
$SKILL/scripts/run.sh design pages p01    # 先出封面
mkdir -p design/refs && cp design/pages/p01/result.png design/refs/cover.png   # 封面认可后作风格参考图
$SKILL/scripts/run.sh design pages p02,p03,p04,p05   # 内页延续封面画法
$SKILL/scripts/run.sh ocr p01,p02,p03,p04,p05
$SKILL/scripts/run.sh plate base p01,p02,p03,p04,p05
$SKILL/scripts/run.sh plate plate p02,p03
$SKILL/scripts/run.sh deck                # → output/重排版.pptx
$SKILL/scripts/run.sh anim-ppt --chain    # → output/动画版-连播.pptx
```

Codex 每次出的图不完全一样，`layout/pNN.py` 里的坐标是按这次的设计稿调的；重新生成后让布局 Agent 按新稿微调即可。
