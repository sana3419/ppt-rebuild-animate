# p02 为什么做这个项目（ink-green）：左侧深墨绿区三条来源（白线图标 + 文字，细分隔线），
# 黄色电流线与右侧配电箱场景都在 base.png；目标大字落在不透明墨绿实色块上；页底黄线 + 通栏结论条
BG = "0F3D33"
WHITE = "F4F6F2"
YEL = "FCD12B"       # 电光黄（取自设计稿目标大字）
GOAL = "064737"      # 目标文字底下的墨绿实色块
BAR = "023F33"       # 页底结论条
LINE_Y = "F7D21F"    # 结论条上沿黄线
DIV = "3A7A5C"       # 来源之间的细分隔线
F = "微软雅黑"
S = 20.5               # 来源正文字号

def src(label, rest, x, y, h=38, w_label=173):
    """一行来源：加粗标签 + 常规正文，两个文本框首尾相接"""
    return [
        ("text", label, (x, y, x + w_label + 6, y + h), S, WHITE, "l", F, True),
        ("text", rest, (x + w_label, y, x + 560, y + h), S, WHITE, "l", F, False),
    ]

ITEMS = [
    ("img", "design/pages/p02/base.png", (0, 0, 1600, 900), "stretch"),
    # 色块：目标底块、页底结论条（+ 上沿黄线）
    ("panel", (67, 555, 737, 748), {"fill": GOAL, "line": None, "radius": 0}),
    ("panel", (0, 784, 1600, 900), {"fill": BAR, "line": None, "radius": 0}),
    ("panel", (0, 781, 1600, 785), {"fill": LINE_Y, "line": None, "radius": 0}),
    # 来源之间的细分隔线
    ("line", 87, 273.3, 703, 273.3, DIV, 1.0),
    ("line", 87, 406.7, 730, 406.7, DIV, 1.0),
    # 白色线性图标：政策文件、电表、团队
    ("img", "layers/p02/obj01.png", (95.8, 180.0, 159.2, 246.7), "contain"),
    ("img", "layers/p02/obj02.png", (94.2, 306.7, 162.5, 379.2), "contain"),
    ("img", "layers/p02/obj03.png", (89.2, 441.7, 168.3, 493.3), "contain"),
    # 文字
    ("text", "为什么做这个项目", (88, 54, 720, 128), 40, WHITE, "l", F, True, {"spacing": 2}),
    *src("政策要求：", "节能降耗纳入考核", 194, 191),
    *src("现场痛点：", "楼宇多、表计分散；", 196, 296),
    ("text", "异常用电靠人工抄表难以及时发现", (198, 340, 740, 378), S, WHITE, "l", F, False),
    *src("团队基础：", "两年物联网项目经验；", 199, 427),
    ("text", "已有 3 栋楼试点数据", (201, 468, 740, 506), S, WHITE, "l", F, False),
    ("text", "目标：校园用电\n实时监测平台", (116, 568, 735, 726), 45, YEL, "l", F, True, {"line_spacing": 0.98, "spacing": 1}),
    ("text", "三条线汇在一起，就是这个平台", (90, 804, 800, 854), 27, WHITE, "l", F, True),
]
