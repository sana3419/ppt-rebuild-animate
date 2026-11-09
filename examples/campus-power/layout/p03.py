# p03 怎么做（ink-green 稿）：右侧配电室场景和黄色电流线在 base.png 里；
# 左侧三个切角实色模块（应用 / 平台 / 采集），平台层最深；不加发光、阴影、渐变字
BG = "0F3D33"
CARD = "094B3B"       # 应用层 / 采集层
CORE = "023428"       # 平台层（最深）
EDGE = "4E9C7C@80"    # 细描边
SEP = "C9D3CC"        # 图标与文字间竖线
WHITE = "F4F6F2"
YEL = "F2C230"
FONT = "微软雅黑"

def chamfer(x1, y1, x2, y2, tl=16, tr=46, br=22, bl=13):
    """切角矩形：左上、右上、右下、左下四个斜角（预览坐标）"""
    return (f"M {x1+tl} {y1} L {x2-tr} {y1} L {x2} {y1+tr} L {x2} {y2-br} "
            f"L {x2-br} {y2} L {x1+bl} {y2} L {x1} {y2-bl} L {x1} {y1+tl} Z")

def card(box, fill, **kw):
    return ("path", chamfer(*box, **kw), {"fill": fill, "line": EDGE, "line_w": 1.0})

ITEMS = [
  ("img", "design/pages/p03/base.png", (0, 0, 1600, 900), "stretch"),
  # 三个切角模块
  card((99, 215, 802, 368), CARD),
  card((99, 400, 840, 573), CORE),
  card((99, 607, 785, 781), CARD),
  # 图标与文字之间的竖分隔线
  ("line", 258, 251, 258, 334, SEP, 1.25),
  ("line", 243, 441, 243, 538, SEP, 1.25),
  ("line", 297, 640, 297, 743, SEP, 1.25),
  # 图标切片
  ("img", "layers/p03/obj01.png", (137.5, 257.5, 230.0, 336.7), "contain"),
  ("img", "layers/p03/obj02.png", (137.5, 448.3, 215.8, 538.3), "contain"),
  ("img", "layers/p03/obj03.png", (134.2, 665.0, 191.7, 740.8), "contain"),
  ("img", "layers/p03/obj04.png", (207.5, 657.5, 275.0, 735.0), "contain"),
  # 标题
  ("text", "怎么做", (100, 50, 420, 162), 59, "FBFBF6", "l", FONT, True),
  # 应用层
  ("text", "应用层：", (284, 236, 560, 290), 28, WHITE, "l", FONT, True),
  ("text", "值班大屏、手机告警、月度报告", (284, 292, 790, 338), 21.5, WHITE, "l", FONT, True),
  # 平台层（焦点：黄字）
  ("text", "平台层：", (270, 419, 560, 482), 34, YEL, "l", FONT, True),
  ("text", "时序数据库 + 异常检测模型", (270, 487, 832, 540), 26, YEL, "l", FONT, True),
  # 采集层
  ("text", "采集层：", (322, 618, 600, 672), 28, WHITE, "l", FONT, True),
  ("text", "智能电表 + LoRa 网关，\n试点 3 栋楼", (322, 672, 780, 768), 23.5, WHITE, "l", FONT, True,
   {"anchor": "t", "line_spacing": 1.0}),
]
