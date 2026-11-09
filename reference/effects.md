# 动画与过渡

## 块动画（`anim/groups/sNN.json` 的 effect）
| effect | 效果 | 时长 |
|---|---|---|
| zoom（默认） | 缩放弹出 0.85→1.04→1.0 带回弹 + 淡入 | 0.35 s |
| wipe | 从左擦除（标题条、横条） | 0.3 s |
| photo | 照片 1.12→1.0 放大淡入 | 0.4 s |
| arrow | 箭头/连线擦除 | 0.25 s |
| pop | 关键数字弹出后再放大 8% 还原 | 0.65 s |
| grow | 甘特条生长（擦除） | 0.45 s |
| wheel | 环形图顺时针转出 | 0.8 s |
| fade | 快速淡入 | 0.25 s |
实现：`compose.py` 用相邻两张状态图做差得到该块独有像素遮罩，只让这块动。

## 时间（`timeline.py`）
- 块出现 = 触发句开讲 − 0.2 s；同句多块错开 0.4 s。
- 翻页倒推：过渡结束后 0.3 s 第一块弹出；上一页最后一块至少在翻页前 0.8 s 出完。

## 过渡（`project.json` 的 chapters / transitions）
- 同章节：**Whip 甩镜** 0.45 s——标题条与页脚原地叠化，内容区连续横向运动模糊甩过。
- 跨章节：**CrossZoom 冲焦** 0.6 s——三遍递进径向缩放模糊 + 中点轻闪白。
- 片尾：淡出黑屏 1 s。
- 可选（compose.py 里保留但不推荐）：Push、Conveyor、Cube、Vortex、Blinds、ZoomIn、Fade。
- 动画版 PPT 里没有甩镜/冲焦，`apply_anim.ps1` 用推入/缩放代替；交付以 MP4 为准。
- 参考：whip pan、gl-transitions CrossZoom；一个片子只用一两种转场。
