"""列出某页全部元素（序号、类型、预览坐标框、内容）。用法: run.sh py list_items.py s05"""
import sys, os, importlib.util
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
s = sys.argv[1]
sp = importlib.util.spec_from_file_location(s, f"{W}/layout/{s}.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
def box(it):
    k = it[0]
    if k in ("img", "shape", "grad", "text", "donut", "panel"): return [round(v) for v in it[2 if k in ("img", "text") else 1]]
    if k == "path":
        from assign import box as _b
        return [round(v) for v in _b(it)]
    if k == "line": return [round(v) for v in it[1:5]]
for i, it in enumerate(m.ITEMS):
    k = it[0]
    desc = it[1] if k == "text" else (os.path.basename(str(it[1])) if k == "img" else (it[2] if k in ("shape", "grad") else (str(it[2].get("fill", ""))[:30] if k == "panel" else "")))
    print(f"{i:3d} {k:5} {box(it)} {str(desc).replace(chr(10), '/')[:40]}")
