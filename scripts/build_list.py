import sys, os, json, html, shutil
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
sys.path.insert(0, W)
from modules_data import M   # 项目目录里的模块清单
K = 2.4
font = ImageFont.truetype(os.path.join(os.environ.get("FONT_DIR", "/mnt/c/Windows/Fonts"), "msyh.ttc"), 30)
BAKED = set(CFG.get("text_baked", []))  # project.json 的 text_baked：字画在底图里、去不掉文本框的页
os.makedirs(f"{W}/overview", exist_ok=True)
allj, rows = {}, []
for s, mods in M.items():
    full = Image.open(f"{W}/slides/{s}.png").convert("RGB")
    clean = Image.open(f"{W}/slides_clean/{s}.png").convert("RGB")
    od = f"{W}/modules/{s}"; shutil.rmtree(od, ignore_errors=True); os.makedirs(od)
    ov = full.copy(); d = ImageDraw.Draw(ov)
    lst = []
    for i, (n, t, b, note) in enumerate(mods, 1):
        x1, y1, x2, y2 = [round(v * K) for v in b]
        px = max(12, round((x2 - x1) * .06)); py = max(12, round((y2 - y1) * .06))
        c = (max(0, x1 - px), max(0, y1 - py), min(3840, x2 + px), min(2160, y2 + py))
        mid = f"{s}-{i:02d}"
        fn = f"{mid}-{n.replace('/', '_')}.png"
        clean.crop(c).save(f"{od}/{fn}")
        lst.append(dict(id=mid, name=n, type=t, box=[x1, y1, x2, y2], crop=list(c),
                        note=note, text_baked=s in BAKED, file=f"modules/{s}/{fn}"))
        d.rectangle((x1, y1, x2, y2), outline=(255, 0, 255), width=5)
        d.rectangle((x1, y1, x1 + 58, y1 + 40), fill=(255, 0, 255))
        d.text((x1 + 4, y1), f"{i}", fill="white", font=font)
    ov.resize((1920, 1080)).save(f"{W}/overview/{s}_标注.jpg", quality=85)
    allj[s] = lst
json.dump(allj, open(f"{W}/modules.json", "w"), ensure_ascii=False, indent=1)

# 汇总表
h = ['<!doctype html><meta charset="utf-8"><title>模块清单</title><style>',
     'body{font-family:"Microsoft YaHei",sans-serif;margin:16px;background:#f5f6f7;color:#222}',
     'h2{margin:28px 0 8px;border-left:6px solid #1f5e45;padding-left:8px}',
     '.ov{max-width:100%;border:1px solid #ccc}',
     'table{border-collapse:collapse;background:#fff;width:100%;margin-top:8px}',
     'td,th{border:1px solid #ddd;padding:4px 8px;font-size:14px;vertical-align:middle}',
     'th{background:#1f5e45;color:#fff}td img{max-height:90px;max-width:260px;background:repeating-conic-gradient(#ddd 0 25%,#fff 0 50%) 0 0/12px 12px}',
     '.warn{color:#b3261e}</style>',
     f'<h1>{CFG.get("name", "PPT")} 模块清单（{sum(map(len, allj.values()))} 个）</h1>',
     '<p>每页上面是标注图（编号对应下表），下面是从“去文字底图”裁出的原始模块（四周留了约6%余量）。'
     '“同款×N”的只提取1个。标<span class=warn>字在图里</span>的页需要 Codex 同时擦字。</p>']
for s, lst in allj.items():
    tag = ' <span class=warn>（字在图里）</span>' if s in BAKED else ''
    h.append(f'<h2 id="{s}">第{int(s[1:])}张 · {len(lst)} 个模块{tag}</h2>')
    h.append(f'<img class=ov src="overview/{s}_标注.jpg">')
    h.append('<table><tr><th>编号</th><th>裁图</th><th>名称</th><th>类型</th><th>位置 (3840×2160)</th><th>备注</th></tr>')
    for m in lst:
        h.append(f'<tr><td>{m["id"]}</td><td><img src="{html.escape(m["file"])}"></td><td>{html.escape(m["name"])}</td>'
                 f'<td>{m["type"]}</td><td>{m["box"]}</td><td>{html.escape(m["note"])}</td></tr>')
    h.append('</table>')
open(f"{W}/模块清单.html", "w", encoding="utf8").write("\n".join(h))
from collections import Counter
print(Counter(m["type"] for l in allj.values() for m in l))
print({s: len(l) for s, l in allj.items()})
