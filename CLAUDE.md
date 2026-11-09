# 本目录 = 中文 PPT 设计、提取、动画与配音视频的创作环境

进入本目录后按 `SKILL.md` 执行（它就是 skill 本体；`AGENTS.md` 是给其它 Agent 的同一份入口）。

- 新任务：在 `projects/<英文名>/` 新建项目目录（见 SKILL.md「0 新建项目」），中间文件和成品都放在项目目录里。
- 命令入口：在项目目录下运行 `scripts/run.sh <命令>`；本机的 Python、Codex、PowerShell 路径在 skill 根目录的 `env.local.sh`。
- 缺依赖先问用户，不往系统 Python 装包。
- 改了脚本后，用一个已完成的项目重跑受影响的阶段（如 `run.sh anim` 看自检、`run.sh anim-ppt` 看动画数）对比结果。
- 本机专属的约定写在 `CLAUDE.local.md`（不进 git）。
