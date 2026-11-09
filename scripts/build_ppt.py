"""按 layout/sNN.py 的布局说明重建幻灯片。
用法（在项目目录下）: $PY $SKILL/scripts/build_ppt.py 输出.pptx s02 [s05 ...]   （只保留列出的页）
布局说明里坐标统一用 1600×900 预览坐标 (x1,y1,x2,y2)。
元素：img / shape / grad / donut / line / text（见各分支注释），以及
  ("panel", box, {fill, ang, line, line_w, radius, geo, glow, shadow, dash})  玻璃卡、发光框等（颜色可写 "C9A24B@60"，fill/line 可为渐变列表）
  ("path", "M x y C … ", {line, line_w, glow, fill})                            任意曲线 / 自定义形状（预览坐标的 SVG 子集）
  text 第 9 项可加 fx 字典：{fill, ang, glow, shadow, outline, spacing, line_spacing, anchor: t|m|b, italic}
project.json 写 "fx": "plain"（或环境变量 FX=plain）时效果收敛、去 AI 味：去掉所有外发光，渐变描边改纯色，渐变字改纯色字。"""
import sys, os, json, copy, importlib.util
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from PIL import Image
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
SRC = P(CFG["source_pptx"])
MODS = ({m["id"]: m for l in json.load(open(f"{W}/modules.json")).values() for m in l}
        if os.path.exists(f"{W}/modules.json") else {})   # A 段设计稿项目没有模块清单
import pptx_fx as FX
from pptx.oxml.ns import qn
PLAIN = (os.environ.get("FX") or CFG.get("fx")) == "plain"

def tone(o, text=False):
    """plain 模式：发光、渐变描边、渐变字都是一眼 AI 的来源，收成纯色细线和纯色字"""
    if not PLAIN: return o
    o = dict(o); o["glow"] = None
    if isinstance(o.get("line"), list): o["line"] = o["line"][-1][1]
    if text: o["fill"] = None
    return o

def load_layout(s):
    spec = importlib.util.spec_from_file_location(s, f"{W}/layout/{s}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

def rgb(c): return RGBColor.from_string(c.lstrip("#"))

import hashlib
def fit_image(path, wpx, hpx):
    """按显示尺寸（4K 页面像素）缩小图片并压缩，结果缓存到 out/_cache；不放大"""
    im = Image.open(path)
    tw, th = int(wpx * 1.8) + 1, int(hpx * 1.8) + 1   # 按约 2880 宽的页面像素保留清晰度，全屏投影足够
    r = min(1.0, max(tw / im.width, th / im.height))
    key = hashlib.md5(f"{path}|{os.path.getmtime(path)}|{r:.3f}".encode()).hexdigest()[:16]
    os.makedirs(f"{W}/out/_cache", exist_ok=True)
    dst = f"{W}/out/_cache/{key}.png"
    if not os.path.exists(dst):
        if r < 1.0: im = im.resize((max(1, round(im.width * r)), max(1, round(im.height * r))), Image.LANCZOS)
        im.save(dst, optimize=True)
    return dst

def build(out, slides, order=None, hook=None):
    """order: 输出页序（默认按页号）；hook(slide, s, L, made): 每页建完后回调，made[i] = 第 i 个布局元素生成的对象列表"""
    prs = Presentation(SRC)
    k = prs.slide_width / 1600          # EMU / 预览像素
    E = lambda v: Emu(int(round(v * k)))
    keep = {int(s[1:]) - 1 for s in slides}
    # 原稿没有的页号（如新加的结尾页 s16）：在末尾补空白页，内容全由布局文件画
    blank = min(prs.slide_layouts, key=lambda l: len(l.placeholders))
    while len(prs.slides) <= max(keep): prs.slides.add_slide(blank)
    # 删掉不需要的页
    ids = prs.slides._sldIdLst
    for i, sid in reversed(list(enumerate(list(ids)))):
        if i not in keep:
            prs.part.drop_rel(sid.rId); ids.remove(sid)
    if order:   # 按指定顺序重排页面
        cur = sorted(slides); els = list(ids)
        for sid in els: ids.remove(sid)
        for s_ in order: ids.append(els[cur.index(s_)])
    for slide, s in zip(prs.slides, order or sorted(slides)):
        L = load_layout(s)
        if getattr(L, "KEEP", False):   # 原页已合格（如已认可的封面），整页原样保留
            for name, path in getattr(L, "KEEP_REPLACE", {}).items():   # 只换掉指定图片（如重拍的写实背景），位置裁切不变
                pic = next(sh for sh in slide.shapes if sh.name == name)
                _, rid = slide.part.get_or_add_image_part(P(path))
                pic._element.blipFill.find(qn("a:blip")).set(qn("r:embed"), rid)
            if hook: hook(slide, s, L, [])
            continue
        tree = slide.shapes._spTree
        for sh in list(slide.shapes): tree.remove(sh._element)   # 清空，全部重建
        bg = slide.background.fill; bg.solid(); bg.fore_color.rgb = rgb(L.BG)
        starts = []
        for it in L.ITEMS:
            starts.append(len(slide.shapes))
            kind = it[0]
            if kind == "img":       # ("img", 模块id或路径, box, fit)
                _, mid, b, fit = it
                path = f"{W}/out/{mid[:3]}/" + os.path.basename(MODS[mid]["file"]) if mid in MODS else mid
                x1, y1, x2, y2 = b; bw, bh = x2 - x1, y2 - y1
                path = fit_image(path, bw, bh)
                if fit == "contain":
                    iw, ih = Image.open(path).size; r = min(bw / iw, bh / ih)
                    w, h = iw * r, ih * r; x1 += (bw - w) / 2; y1 += (bh - h) / 2; bw, bh = w, h
                elif fit == "cover":   # 等比铺满后裁掉多余部分
                    iw, ih = Image.open(path).size; r = max(bw / iw, bh / ih)
                    pic = slide.shapes.add_picture(path, E(x1), E(y1), E(bw), E(bh))
                    cw, ch = bw / (iw * r), bh / (ih * r)
                    pic.crop_left = pic.crop_right = (1 - cw) / 2; pic.crop_top = pic.crop_bottom = (1 - ch) / 2
                    continue
                slide.shapes.add_picture(path, E(x1), E(y1), E(bw), E(bh))
            elif kind == "shape":   # ("shape", box, fill, line, radius[, 形状名如 HEXAGON/RIGHT_ARROW/DOWN_ARROW/OVAL/CHEVRON])
                _, b, fill, line, rad, *geo = it
                x1, y1, x2, y2 = b
                kind_ = getattr(MSO_SHAPE, geo[0]) if geo else (MSO_SHAPE.ROUNDED_RECTANGLE if rad else MSO_SHAPE.RECTANGLE)
                sp = slide.shapes.add_shape(kind_, E(x1), E(y1), E(x2 - x1), E(y2 - y1))
                if rad and not geo: sp.adjustments[0] = rad
                sp.fill.solid(); sp.fill.fore_color.rgb = rgb(fill)
                if line: sp.line.color.rgb = rgb(line); sp.line.width = Pt(1.5)
                else: sp.line.fill.background()
                sp.shadow.inherit = False
            elif kind == "grad":    # ("grad", box, 颜色, 起始不透明度%, 结束不透明度%, 角度) 左→右渐隐遮罩
                _, b, col, a0, a1, ang = it
                x1, y1, x2, y2 = b
                sp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, E(x1), E(y1), E(x2 - x1), E(y2 - y1))
                sp.line.fill.background(); sp.shadow.inherit = False
                from lxml import etree
                A = "http://schemas.openxmlformats.org/drawingml/2006/main"
                spPr = sp._element.spPr
                for el in spPr.findall(f"{{{A}}}solidFill") + spPr.findall(f"{{{A}}}noFill"): spPr.remove(el)
                g = etree.fromstring(f'''<a:gradFill xmlns:a="{A}" rotWithShape="1"><a:gsLst>
                  <a:gs pos="0"><a:srgbClr val="{col}"><a:alpha val="{a0*1000}"/></a:srgbClr></a:gs>
                  <a:gs pos="100000"><a:srgbClr val="{col}"><a:alpha val="{a1*1000}"/></a:srgbClr></a:gs>
                  </a:gsLst><a:lin ang="{ang*60000}" scaled="0"/></a:gradFill>''')
                spPr.insert(list(spPr).index(spPr.find(f"{{{A}}}prstGeom")) + 1, g)
            elif kind == "donut":   # ("donut", box, [(名称, 数值, 颜色), ...], 内圈占比%)
                _, b, data, hole = it
                from pptx.chart.data import CategoryChartData
                from pptx.enum.chart import XL_CHART_TYPE
                cd = CategoryChartData(); cd.categories = [d[0] for d in data]; cd.add_series("s", [d[1] for d in data])
                x1, y1, x2, y2 = b
                gf = slide.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, E(x1), E(y1), E(x2 - x1), E(y2 - y1), cd)
                ch = gf.chart; ch.has_legend = False; ch.has_title = False
                plot = ch.plots[0]; plot.has_data_labels = False
                from lxml import etree
                C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
                hs = plot._element.find(f"{{{C}}}holeSize")
                if hs is None:
                    hs = etree.SubElement(plot._element, f"{{{C}}}holeSize")
                hs.set("val", str(hole))
                for pt, d in zip(plot.series[0].points, data):
                    pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb(d[2])
                    pt.format.line.color.rgb = rgb("FFFFFF"); pt.format.line.width = Pt(2)
            elif kind == "panel":   # ("panel", box, opts)
                _, b, o = it; o = tone(o)
                x1, y1, x2, y2 = b
                geo = getattr(MSO_SHAPE, o["geo"]) if o.get("geo") else (MSO_SHAPE.ROUNDED_RECTANGLE if o.get("radius") else MSO_SHAPE.RECTANGLE)
                sp = slide.shapes.add_shape(geo, E(x1), E(y1), E(x2 - x1), E(y2 - y1))
                if o.get("radius") and not o.get("geo"): sp.adjustments[0] = o["radius"]
                FX.style_shape(sp, k, o.get("fill"), o.get("ang", 90), o.get("line"), o.get("line_w", 1.0), o.get("glow"), o.get("shadow"), o.get("dash"))
            elif kind == "path":    # ("path", d, opts)
                _, d, o = it; o = tone(o)
                pts = FX.path_points(d); xs = [v for _, n in pts for v in n[0::2]]; ys = [v for _, n in pts for v in n[1::2]]
                sp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, E(min(xs)), E(min(ys)), E(max(1, max(xs) - min(xs))), E(max(1, max(ys) - min(ys))))
                FX.set_path(sp, k, d, closed_fill=o.get("fill") is not None)
                FX.style_shape(sp, k, o.get("fill"), o.get("ang", 90), o.get("line"), o.get("line_w", 1.5), o.get("glow"), o.get("shadow"), o.get("dash"))
            elif kind == "line":    # ("line", x1,y1,x2,y2, 颜色, 粗细pt)
                _, x1, y1, x2, y2, col, wpt = it
                ln = slide.shapes.add_connector(1, E(x1), E(y1), E(x2), E(y2))
                ln.line.color.rgb = rgb(col); ln.line.width = Pt(wpt)
            elif kind == "text":    # ("text", 文字, box, 字号pt, 颜色, 对齐, 字体, 加粗)
                _, t, b, size, color, align, font, bold, fx = (list(it) + [None] * 9)[:9]
                fx = tone(fx or {}, text=True)
                x1, y1, x2, y2 = b
                tb = slide.shapes.add_textbox(E(x1), E(y1), E(x2 - x1), E(y2 - y1))
                tf = tb.text_frame; tf.word_wrap = True
                tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "b": MSO_ANCHOR.BOTTOM}.get(fx.get("anchor"), MSO_ANCHOR.MIDDLE)
                for n, line in enumerate(t.split("\n")):
                    p = tf.paragraphs[0] if n == 0 else tf.add_paragraph()
                    p.alignment = {"l": PP_ALIGN.LEFT, "r": PP_ALIGN.RIGHT}.get(align, PP_ALIGN.CENTER)
                    if fx.get("line_spacing"): p.line_spacing = fx["line_spacing"]
                    r = p.add_run(); r.text = line
                    f = r.font; f.size = Pt(size); f.bold = bold if bold is not None else True
                    f.name = font or "黑体"; f.color.rgb = rgb(color or "000000")
                    rpr = r._r.get_or_add_rPr()
                    # 黑体的数字/小数点字形偏宽（“5.4”像“5. 4”），西文和数字改用 Arial，中文仍用黑体
                    lat = rpr.get_or_add_latin()
                    lat.set("typeface", "Arial" if (font or "黑体") == "黑体" else (font or "黑体"))
                    for tag in ("a:ea", "a:cs"):
                        el = rpr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}" + tag[2:])
                        if el is None:
                            el = rpr.makeelement(qn(tag), {}); rpr.append(el)
                        el.set("typeface", font or "黑体")
                    if fx.get("italic"): f.italic = True
                    if any(fx.get(x) is not None for x in ("fill", "glow", "shadow", "outline", "spacing")):
                        FX.style_run(r, k, fx.get("fill"), fx.get("ang", 90), fx.get("glow"), fx.get("shadow"), fx.get("outline"), fx.get("spacing"))
        if hook:
            shp = list(slide.shapes); starts.append(len(shp))
            hook(slide, s, L, [shp[starts[i]:starts[i + 1]] for i in range(len(L.ITEMS))])
    # 清掉原页底图留下的、已不再引用的图片关系，避免文件里残留旧图片
    for slide in prs.slides:
        xml = slide._element.xml
        for rid, rel in list(slide.part.rels.items()):
            if rel.reltype.endswith("/image") and f'"{rid}"' not in xml:
                slide.part.drop_rel(rid)
    prs.save(out)

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2:])
