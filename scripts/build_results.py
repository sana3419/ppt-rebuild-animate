"""结果预览表：原图 / 透明结果（棋盘格背景）/ 审查结论"""
import json, os, glob, html
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
M = json.load(open(f"{W}/modules.json"))
st = {}
for f in sorted(glob.glob(f"{W}/out/_review/*.json"), key=os.path.getmtime):
    for r in json.load(open(f)): st[r["id"]] = r
redo = json.load(open(f"{W}/out/redo.json")); native = json.load(open(f"{W}/out/native.json"))
def status(i, has):
    if i in redo: return "redo", "待Codex重画：" + redo[i]
    if i in native: return "native", "改用PPT形状：" + native[i]
    if i in st and st[i]["verdict"] == "PASS": return "pass", "通过"
    return ("todo", "未生成") if not has else ("todo", "未审")
cnt = {}
rows = []
for s, l in M.items():
    rows.append(f'<h2 id="{s}">第{int(s[1:])}张</h2><table><tr><th>编号</th><th>名称</th><th>原图</th><th>结果</th><th>状态</th></tr>')
    for m in l:
        out = f"out/{s}/" + os.path.basename(m["file"]); has = os.path.exists(f"{W}/{out}")
        k, txt = status(m["id"], has); cnt[k] = cnt.get(k, 0) + 1
        res = f'<img class=chk src="{html.escape(out)}">' if has and k != "todo" or (has and k == "todo") else ""
        rows.append(f'<tr class={k}><td>{m["id"]}</td><td>{html.escape(m["name"])}<br><small>{m["type"]}</small></td>'
                    f'<td><img src="{html.escape(m["file"])}"></td><td>{res}</td><td>{html.escape(txt)}</td></tr>')
    rows.append("</table>")
head = f'''<!doctype html><meta charset="utf-8"><title>模块结果</title><style>
body{{font-family:"Microsoft YaHei",sans-serif;margin:16px;background:#f5f6f7;color:#222}}
h2{{margin:28px 0 8px;border-left:6px solid #1f5e45;padding-left:8px}}
table{{border-collapse:collapse;background:#fff;width:100%}}
td,th{{border:1px solid #ddd;padding:4px 8px;font-size:14px;vertical-align:middle}}
th{{background:#1f5e45;color:#fff}}
td img{{max-height:110px;max-width:300px}}
img.chk{{background:repeating-conic-gradient(#ccc 0 25%,#fff 0 50%) 0 0/14px 14px}}
tr.pass td:last-child{{color:#1f7a3a}} tr.redo td:last-child{{color:#b3261e}}
tr.native td:last-child{{color:#8a5a00}} tr.todo td:last-child{{color:#888}}
.sum span{{display:inline-block;margin-right:18px}}
</style><h1>{CFG.get('name', 'PPT')} 模块结果</h1>
<p class=sum><span>通过 {cnt.get("pass",0)}</span><span>待Codex重画 {cnt.get("redo",0)}</span>
<span>改用PPT形状 {cnt.get("native",0)}</span><span>未生成 {cnt.get("todo",0)}</span></p>
<p>“结果”列铺在棋盘格上，棋盘格即透明区域。可直接用的透明PNG在 out\\sNN\\ 下。</p>'''
open(f"{W}/结果预览.html", "w", encoding="utf8").write(head + "\n".join(rows))
print(cnt)
