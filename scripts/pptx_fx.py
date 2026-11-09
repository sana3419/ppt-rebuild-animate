"""DrawingML 效果：半透明/多段渐变填充、半透明或渐变描边、外发光、软阴影、文字发光与渐变字、任意曲线（custGeom）。
build_ppt.py 的 panel / path 元素和 text 的 fx 参数调用这里。坐标、尺寸都用 1600×900 预览像素，k = EMU/像素。
颜色写法："C9A24B" 或 "C9A24B@60"（60% 不透明）。渐变写法：[(位置0~100, "颜色@不透明度"), ...]。"""
import re
from lxml import etree
from pptx.oxml.ns import qn

A = "http://schemas.openxmlformats.org/drawingml/2006/main"

def _col(c):
    """"C9A24B@60" → <a:srgbClr val=…><a:alpha val=60000/></a:srgbClr> 的 XML 片段"""
    v, _, a = str(c).lstrip("#").partition("@")
    alpha = f'<a:alpha val="{int(float(a) * 1000)}"/>' if a else ""
    return f'<a:srgbClr val="{v.upper()}">{alpha}</a:srgbClr>'

def fill_xml(fill, ang=90):
    """单色（可带透明度）或多段渐变；ang 为渐变方向角度（0=左→右，90=上→下）"""
    if fill is None: return "<a:noFill/>"
    if isinstance(fill, (list, tuple)):
        gs = "".join(f'<a:gs pos="{int(p * 1000)}">{_col(c)}</a:gs>' for p, c in fill)
        return f'<a:gradFill rotWithShape="1"><a:gsLst>{gs}</a:gsLst><a:lin ang="{int(ang * 60000)}" scaled="0"/></a:gradFill>'
    return f"<a:solidFill>{_col(fill)}</a:solidFill>"

def effects_xml(k, glow=None, shadow=None):
    """glow=(颜色@不透明度, 半径px)；shadow=(模糊px, 距离px, 方向度, 不透明度%)；顺序必须 glow 在 outerShdw 前"""
    out = ""
    if glow:
        c, r = glow; out += f'<a:glow rad="{int(r * k)}">{_col(c)}</a:glow>'
    if shadow:
        b, d, ang, a = shadow
        out += (f'<a:outerShdw blurRad="{int(b * k)}" dist="{int(d * k)}" dir="{int(ang * 60000)}" algn="ctr" rotWithShape="0">'
                f'{_col(f"000000@{a}")}</a:outerShdw>')
    return f"<a:effectLst>{out}</a:effectLst>" if out else ""

def _frag(xml):
    return etree.fromstring(f'<r xmlns:a="{A}">{xml}</r>')

def style_shape(sp, k, fill=None, ang=90, line=None, line_w=1.0, glow=None, shadow=None, dash=None):
    """重写形状的填充、描边、效果。line 可为颜色或渐变列表；line_w 单位 pt"""
    spPr = sp._element.spPr
    for tag in ("a:solidFill", "a:gradFill", "a:noFill", "a:pattFill", "a:ln", "a:effectLst"):
        for el in spPr.findall(qn(tag)): spPr.remove(el)
    geom = spPr.find(qn("a:prstGeom"))
    if geom is None: geom = spPr.find(qn("a:custGeom"))
    pos = list(spPr).index(geom) + 1
    ln = (f'<a:ln w="{int(line_w * 12700)}">{fill_xml(line, ang)}'
          + (f'<a:prstDash val="{dash}"/>' if dash else "") + '<a:round/></a:ln>') if line else '<a:ln><a:noFill/></a:ln>'
    for el in reversed(list(_frag(fill_xml(fill, ang) + ln + effects_xml(k, glow, shadow)))):
        spPr.insert(pos, el)
    # 去掉主题样式引用里的默认阴影/描边
    st = sp._element.find(qn("p:style"))
    if st is not None: sp._element.remove(st)

def style_run(r, k, fill=None, ang=90, glow=None, shadow=None, outline=None, spacing=None):
    """文字：渐变或半透明字色、发光、阴影、描边、字距（pt）。在 python-pptx 设完字体颜色后调用"""
    rpr = r._r.get_or_add_rPr()
    if spacing is not None: rpr.set("spc", str(int(spacing * 100)))
    old = {t: rpr.findall(qn(t)) for t in ("a:ln", "a:solidFill", "a:gradFill", "a:effectLst")}
    for els in old.values():
        for el in els: rpr.remove(el)
    keep_fill = old["a:solidFill"] + old["a:gradFill"]
    new = []
    if outline: new += list(_frag(f'<a:ln w="{int(outline[1] * 12700)}">{fill_xml(outline[0])}</a:ln>'))
    else: new += old["a:ln"]
    new += list(_frag(fill_xml(fill, ang))) if fill is not None else keep_fill
    new += list(_frag(effects_xml(k, glow, shadow)))
    for i, el in enumerate(new): rpr.insert(i, el)  # ln、填充、效果必须在 latin/ea 之前

_TOK = re.compile(r"[MLCQZmlcqz]|-?\d+(?:\.\d+)?")
def path_points(d):
    """解析 SVG 子集：M x y / L x y / C x1 y1 x2 y2 x y / Q x1 y1 x y / Z（绝对坐标）"""
    toks = _TOK.findall(d); cmds = []; i = 0
    n = {"M": 2, "L": 2, "C": 6, "Q": 4, "Z": 0}
    while i < len(toks):
        c = toks[i].upper(); i += 1
        while True:
            nums = [float(t) for t in toks[i:i + n[c]]]; i += n[c]
            cmds.append((c, nums))
            if c == "Z" or i >= len(toks) or toks[i].upper() in n: break
            if c == "M": c = "L"
    return cmds

def set_path(sp, k, d, closed_fill=False):
    """把形状几何换成任意路径；d 用预览坐标，形状本身已按路径外接框放好"""
    cmds = path_points(d)
    xs = [v for _, nums in cmds for v in nums[0::2]]; ys = [v for _, nums in cmds for v in nums[1::2]]
    x0, y0 = min(xs), min(ys); w, h = max(1, max(xs) - x0), max(1, max(ys) - y0)
    P = lambda x, y: f'<a:pt x="{int((x - x0) * k)}" y="{int((y - y0) * k)}"/>'
    body = ""
    for c, v in cmds:
        if c == "M": body += f"<a:moveTo>{P(*v)}</a:moveTo>"
        elif c == "L": body += f"<a:lnTo>{P(*v)}</a:lnTo>"
        elif c == "C": body += f"<a:cubicBezTo>{P(v[0], v[1])}{P(v[2], v[3])}{P(v[4], v[5])}</a:cubicBezTo>"
        elif c == "Q": body += f"<a:quadBezTo>{P(v[0], v[1])}{P(v[2], v[3])}</a:quadBezTo>"
        elif c == "Z": body += "<a:close/>"
    W_, H_ = int(w * k), int(h * k)
    geo = _frag(f'<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="0" t="0" r="r" b="b"/>'
                f'<a:pathLst><a:path w="{W_}" h="{H_}"{"" if closed_fill else " fill=\"none\""}>{body}</a:path></a:pathLst></a:custGeom>')[0]
    spPr = sp._element.spPr; old = spPr.find(qn("a:prstGeom"))
    spPr.replace(old, geo)
    return x0, y0, w, h
