# 字体

Codex 出的设计稿常用比微软雅黑更粗、更圆的标题字；重建成可编辑 PPT 时只用系统自带字体，笔画会偏细。装几款合适的字体，重建版才能和设计稿对上。

## 推荐（以各字体官方授权页为准，使用前自行核对）

| 用途 | 字体（PowerPoint 里的名字） | 格式 | 说明 |
|---|---|---|---|
| 粗标题、大数字 | HarmonyOS Sans SC（Black / Bold） | TTF | 免费商用，可嵌入 |
| 粗标题、大数字 | OPPOSans（H / B） | TTF | 免费商用，可嵌入 |
| 粗标题 | 阿里巴巴普惠体（Heavy / Bold） | TTF / OTF | 免费商用；用 TTF 版才能嵌入 |
| 粗标题 | 优设标题黑、庞门正道标题体 | TTF | 免费商用的标题字 |
| 正文 | HarmonyOS Sans SC / OPPOSans / MiSans（Regular、Medium） | TTF | 正文字重齐全 |
| 正文、标题 | 思源黑体 Source Han Sans CN | OTF | 开源（OFL）；**OTF，PowerPoint 嵌入不了** |
| 宋体标题 | 思源宋体 Source Han Serif CN | OTF | 开源（OFL）；同样嵌入不了 |
| 书法金句 | 演示春风楷、演示夏行楷、庞门正道粗书体 | TTF | 免费商用（以官方说明为准） |
| 西文数字 | Roboto、Oswald、Bebas Neue | TTF | 开源 |

方正、汉仪、华康、字魂、DIN 等商用字体需要购买授权，比赛内部使用前也要确认。本仓库不附带任何字体文件。

## 用法
- 风格卡 `fonts` 写字体在 PowerPoint 里的名字（中文名或英文名都行），布局里 `text` 的字体参数用同一个名字。
- `run.sh fonts`：检查项目布局和风格卡用到的字体是否已装、能否嵌入；`run.sh fonts 黑` 搜索已装字体的确切名字。
- 装完字体要**重开 PowerPoint** 再渲染，否则还是旧的替换字体。
- 换电脑放映（比赛现场的电脑多半没装这些字体）：`run.sh embed-fonts output/重排版.pptx` 另存一份嵌入字体的副本。OTF 字体和标了「禁止嵌入」的字体嵌不进去——这类字体用在标题上时，把标题转成图片，或换一款 TTF 字体。
