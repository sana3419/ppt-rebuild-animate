# 已踩过的坑

## PowerPoint（Windows，经 WSL 调用）
- 只用 `scripts/env.sh` 的 `pps` 调 `scripts/ps/*.ps1`：自动 `wslpath -w` 转路径（`\\wsl.localhost\...` 可正常读写），`flock /tmp/ppt_render.lock` 串行。
- `CreateVideo`（导出视频）经脚本调用**不会启动**（状态一直 0），无窗口/有窗口都一样 → 视频一律由 `compose.py` 逐帧合成。
- 不要 `taskkill` PowerPoint，也不要关闭 `Presentations` 里的文件——用户可能正在用。PowerPoint 卡住时请用户手动处理。
- 测试时打开的副本若留在 PowerPoint 里，会弹「是否保存」：告诉用户点「不保存」。

## Shell
- `pkill -f <字符串>` 会匹配到运行它的那条 shell 命令本身，把自己杀掉。改用 `pgrep -f "名字[x]"` 这种不会匹配自身的写法再 `kill`。

## 语音识别 / 模型
- faster-whisper **不要加 initial_prompt**：会让开头一段识别成乱码。
- 结果是繁体，对齐前用 opencc t2s 转简体。
- 模型（HuggingFace）首次运行时下载到 `models/hf/`；网络慢就临时设 `http(s)_proxy` 代理。下载完可在 `env.local.sh` 设 `HF_HUB_OFFLINE=1` 离线运行。
- PyAV 版本不兼容时不要传文件路径，自己读 wav 成 numpy 再交给 transcribe。

## AI 抠图（Codex）
- 实心纯色形状（卡片、徽章、页码圆、标题条）去字后极易被挖出透明洞 → 直接用 PPT 原生形状，不送 Codex。
- 只让 Codex 生成；审查交给 Agent（子 Agent 或另一个模型）；审查通过的模块**永不**重新生成（批次重跑曾覆盖已通过的版本）。
- 「几乎全透明」检查对细线箭头要放宽。
- 额度：日志出现 usage limit 立即停，重跑同一命令续上。

## 排版与动画
- 合组后层次会乱：按「谁压着谁」拓扑排序（build_anim.py 已处理），改完用渲染对比逐像素检查。
- 黑体的数字/小数点字形偏宽（「5.4」像「5. 4」）→ 西文和数字用 Arial。
- 图片按显示尺寸压缩后再放进 PPT，文件能小好几倍。
- 讲稿第一行若是标题残片要删掉，否则会抢走同名触发句。
- 原 PPT 文件页序可能是错的，以讲稿与印刷页码为准。
