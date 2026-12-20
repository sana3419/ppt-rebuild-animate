# 给编程 Agent 的说明

本仓库是一个 PPT 制作 skill，适用于任何能读文件、能执行 shell 命令的编程 Agent（GitHub Copilot / Fusion、Claude Code、Codex CLI、Cursor、Gemini CLI 等）。

- 完整流程、命令、确认点和规则都在 `SKILL.md`，开始任何任务前先读它。
- 每次任务在 `projects/<英文名>/` 建项目目录，命令在项目目录下经 `scripts/run.sh` 运行；本机路径在 `env.local.sh`（见 README）。
- `SKILL.md` 里「派子 Agent」的步骤（逐页审查、逐页排版、逐页分组）：支持子 Agent 就按 `reference/agents/` 的模板并行派发；不支持就由你按同一份模板逐页自己做。
- 带 ★ 的确认点必须停下来等用户确认。
- 缺依赖先问用户，不往系统 Python 装包；调 PowerPoint 只经 `scripts/env.sh` 的 `pps`，不强杀 PowerPoint、不关闭用户已打开的文件。
