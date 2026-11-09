# 子 Agent 指令模板：按设计稿重建可编辑页（B 段，A 段设计稿项目，每页一个 Agent）

> 主 Agent 派发时替换 `{项目}`、`{页}`。普通乱 PPT 项目用 `layout.md`，不用本文件。

工作目录：`{项目}`（下文路径都相对它）。`SKILL` 是 skill 根目录（主 Agent 派发时写明绝对路径）。命令一律在项目目录下经 `$SKILL/scripts/run.sh` 运行（它读取本机环境配置）；单个 Python 脚本用 `$SKILL/scripts/run.sh py 脚本名 参数`。

目标：把已认可的设计稿 `design/pages/{页}/result.png` 重建成一页**可编辑** PPT：背景是一张图，卡片和线条是 PPT 形状，文字是文本框，图标是透明小图，照片换回用户原图。观感尽量贴近设计稿；每张卡片和它上面的字、图标以后要一起做动画，所以**不许把卡片或字烙在背景图里**。

## 你要交付的
只写 `layout/{页}.py`。不改任何脚本、图片和 json。

## 材料
- 设计稿：`design/pages/{页}/result.png`（1920×1080；布局坐标是 1600×900，设计稿坐标 ÷1.2）
- 纯背景：`design/pages/{页}/base.png`（去掉了文字、卡片、图标、照片）——铺满全页 `("img", "design/pages/{页}/base.png", (0,0,1600,900), "stretch")`
- 文字：`design/plan.json` 里本页的 `title`、`content`、`header`、`page_no`、`deck.footer`——**逐字照搬，一个字不改**；规划单里的 `\v` 是换行，写成 `\n`。
- 文字位置：`design/pages/{页}/ocr.json` 的 `items`（每条原文在设计稿上的框 `box`、估计字号 `size_pt`、颜色 `color`，均为预览坐标）。颜色是估的，不对就以设计稿为准取色。
- 图标、装饰：`layers/{页}/pieces.json`（透明切片的文件名和框），用 `("img", "layers/{页}/objNN.png", box, "contain")`。
- 照片：规划单本页的 `images[].file`（用户原图）。用 `img_fx.photo(...)` 裁切、调色、渐隐（见 `scripts/img_fx.py` 开头说明），不要用设计稿里重画的照片。截图、证书 `no_crop` 只缩放不裁。

## 布局文件
格式见 `scripts/build_ppt.py` 开头。设计稿页常用：
```python
import img_fx   # build_ppt 会把 scripts/ 加进路径，布局里直接 import
BG = "0E1A33"
ITEMS = [
  ("img", "design/pages/{页}/base.png", (0, 0, 1600, 900), "stretch"),
  # 玻璃卡：半透明白色对角渐变 + 半透明金细边 + 软阴影。半透明卡不要加 glow（光会透出来让卡面发灰）
  ("panel", (x1,y1,x2,y2), {"fill": [(0, "FFFFFF@14"), (100, "FFFFFF@4")], "ang": 45, "line": "C9A24B@65", "line_w": 1.0, "radius": 0.1, "shadow": (24, 8, 90, 40)}),
  # 焦点卡：较不透明的深色 + 渐变金边 + 外发光
  ("panel", (x1,y1,x2,y2), {"fill": [(0, "1F3B66@88"), (100, "0E1A33@94")], "line": [(0, "F3D58A"), (100, "C9A24B@60")], "line_w": 2, "radius": 0.08, "glow": ("E3C77A@40", 16)}),
  # 发光金线 / 曲线（SVG 子集 M L C Q Z，预览坐标）
  ("path", "M 520 265 C 700 265 760 430 960 430", {"line": "E3C77A", "line_w": 2.2, "glow": ("E3C77A@55", 8)}),
  # 渐变金字 + 微光
  ("text", "焦点关键词", (x1,y1,x2,y2), 30, "E3C77A", "c", "微软雅黑", True, {"fill": [(0, "FBE7A8"), (55, "E3C77A"), (100, "B8892F")], "glow": ("C9A24B@35", 5)}),
  # 普通文字
  ("text", "“人工智能+”行动 · 科技兴警", (x1,y1,x2,y2), 13, "F2F4F7", "l", "微软雅黑", False),
  # 照片：原图裁切、调成夜色、下沿渐隐
  ("img", img_fx.photo("input/photo-honor-guard.jpg", (0,0,1600,480), fade=[("bottom", 0, 0.4)], grade=("14233F", 0.35, 0.85)), (0,0,1600,480), "stretch"),
]
```
- 叠放顺序：背景 → 照片 → 卡片 → 线条 → 图标 → 文字。
- 字体：中文 `微软雅黑`，金句 `楷体`；书法大字（如「奔赴一线」）用 `华文行楷` 或 `楷体` 加渐变金和发光。
- 字号：先用 `ocr.json` 的 `size_pt`，再按渲染结果微调；同类文字统一字号。文本框比字略宽，避免换行意外。

## 步骤
1. 看设计稿和 `base.png`、`pieces.json`，列出本页要画的卡片、线、图标、照片、文字。
2. 写 `layout/{页}.py`。
3. `$SKILL/scripts/run.sh render {页}` → 看 `render/{页}/compare.jpg`（上设计稿、下重建）和 `new.jpg`，必要时裁图放大。反复调到：字都在框里、不溢出不重叠、卡片位置大小和设计稿一致、整体观感接近。
4. 自查文字：`new.jpg` 上的字和规划单逐字一致。

## 回复
一段话：用了多少形状、图片、文本框；和设计稿相比还差在哪（比如某个光效做不出来、某张图标缺失）；需要主 Agent 补什么（比如对象板漏了某个图标）。
