本仓库是中文 PPT 制作 skill。开始任何任务前先读 `SKILL.md`（流程、命令、★确认点、规则），并遵守 `AGENTS.md`。

- 出图用本机 Agent 自带的生图工具：在 `env.local.sh` 设 `IMG_BACKEND=agent`，`run.sh design|plate` 会写 `prompt.txt`/`refs.txt`，你出图存成同目录 `result.png` 后重跑同一命令。
- 逐页审查、排版、分组：能派子 Agent 就按 `reference/agents/` 模板并行（Fusion 下审查可交给另一个模型），否则逐页自己做。
