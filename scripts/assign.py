"""按 scripts/sNN.json 把元素归到讲述块，输出标注图和归组结果。用法: python assign.py s05 [s06 ...]
sNN.json 格式:
{"blocks": [{"name": "块名", "regions": [[x1,y1,x2,y2], ...], "include": [序号...], "exclude": [序号...],
             "cue": "触发这一块的那句讲稿（原文）", "effect": "zoom|wipe|photo|arrow|pop|grow|wheel|fade"}],
 "base_note": "底座说明"}
坐标为1600×900预览坐标；元素中心点落在某块的 regions 内即归入该块（按块的顺序取第一个命中），include/exclude 用序号强制指定。
不属于任何块的元素 = 底座（随翻页出现）。"""
import sys, os, json, importlib.util
from PIL import Image, ImageDraw, ImageFont
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
COL = [(230, 57, 70), (29, 120, 220), (46, 170, 80), (240, 150, 0), (150, 70, 200), (0, 170, 170), (220, 60, 160), (120, 120, 0), (90, 90, 255), (200, 100, 40), (0, 120, 90), (160, 0, 60)]
font = ImageFont.truetype(os.path.join(os.environ.get("FONT_DIR", "/mnt/c/Windows/Fonts"), "msyhbd.ttc"), 30)
def box(it):
    k = it[0]
    if k in ("img", "text"): return it[2]
    if k == "donut": return it[1]
    if k in ("shape", "grad", "panel"): return it[1]
    if k == "path":
        from pptx_fx import path_points
        pts = path_points(it[1]); xs = [v for _, n in pts for v in n[0::2]]; ys = [v for _, n in pts for v in n[1::2]]
        return (min(xs), min(ys), max(xs), max(ys))
    if k == "line": x1, y1, x2, y2 = it[1:5]; return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
def assign(s):
    sp = importlib.util.spec_from_file_location(s, f"{W}/layout/{s}.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    gp = f"{W}/anim/groups/{s}.json"
    cfg = json.load(open(gp, encoding="utf8")) if os.path.exists(gp) else {"blocks": [], "base_note": "整页随翻页出现"}
    if getattr(m, "KEEP", False): m.ITEMS = []   # 原样保留的页（如封面）不拆块
    blocks = cfg["blocks"]; owner = {}
    for bi, b in enumerate(blocks):
        for i in b.get("include", []): owner[i] = bi
    for i, it in enumerate(m.ITEMS):
        if i in owner: continue
        x1, y1, x2, y2 = box(it); cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        if (x2 - x1) * (y2 - y1) >= 1600 * 900 * 0.9: continue   # 整页背景中心在页面正中，不按区域归块（要动它只能用 include）
        for bi, b in enumerate(blocks):
            if i in b.get("exclude", []): continue
            if any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in b.get("regions", [])):
                owner[i] = bi; break
    return m, cfg, owner
def draw(s, m, cfg, owner):
    pos = (CFG.get("order") or []).index(s) + 1 if s in (CFG.get("order") or []) else int(s[1:])
    src = next((f for f in (f"{W}/render/full/r{int(s[1:]):02d}.png", f"{W}/render/deck/r{pos:02d}.png") if os.path.exists(f)), None)
    im = Image.open(src).convert("RGB").resize((1600, 900))
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for i, it in enumerate(m.ITEMS):
        if i not in owner: continue
        c = COL[owner[i] % len(COL)]; x1, y1, x2, y2 = box(it)
        d.rectangle((x1, y1, x2, y2), fill=c + (38,), outline=c + (200,), width=2)
    for bi, b in enumerate(cfg["blocks"]):
        its = [box(m.ITEMS[i]) for i, o in owner.items() if o == bi]
        if not its: continue
        x1 = min(b_[0] for b_ in its); y1 = min(b_[1] for b_ in its)
        c = COL[bi % len(COL)]; d.rectangle((x1, y1, x1 + 44, y1 + 36), fill=c + (235,)); d.text((x1 + 6, y1), str(bi + 1), fill="white", font=font)
    out = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    os.makedirs(f"{W}/anim/分组图", exist_ok=True); out.save(f"{W}/anim/分组图/{s}.jpg", quality=88)
if __name__ == "__main__":
    for s in sys.argv[1:]:
        m, cfg, owner = assign(s); draw(s, m, cfg, owner)
        base = [i for i in range(len(m.ITEMS)) if i not in owner]
        print(f"{s}: {len(cfg['blocks'])} 块, 归组 {len(owner)} 个元素, 底座 {len(base)} 个")
        for bi, b in enumerate(cfg["blocks"]):
            ids = [i for i, o in owner.items() if o == bi]
            txt = [m.ITEMS[i][1].replace(chr(10), '')[:12] for i in ids if m.ITEMS[i][0] == "text"]
            print(f"  {bi+1:2d}. {b['name']}  [{b.get('effect','')}]  元素{len(ids)}  触发「{b.get('cue','')[:16]}」  字:{'/'.join(txt)[:70]}")
        print("  底座:", "/".join(m.ITEMS[i][1].replace(chr(10), '')[:10] for i in base if m.ITEMS[i][0] == "text")[:120])
