"""列出某页每个模块的状态和可用图片。用法: run.sh py status.py s05
状态: PASS=用图片 / NATIVE=审查退回，用PPT形状画 / REDO=待重画（若仍未通过也用形状或近似处理）/ NONE=没有可用图片"""
import sys, os, json, glob
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
from PIL import Image
st = {}
for f in sorted(glob.glob(f"{W}/out/_review/*.json"), key=os.path.getmtime):
    for r in json.load(open(f)): st[r["id"]] = r
native = json.load(open(f"{W}/out/native.json")) if os.path.exists(f"{W}/out/native.json") else {}
redo = json.load(open(f"{W}/out/redo.json")) if os.path.exists(f"{W}/out/redo.json") else {}
s = sys.argv[1]
for m in json.load(open(f"{W}/modules.json"))[s]:
    i = m["id"]; out = f"out/{s}/" + os.path.basename(m["file"]); has = os.path.exists(f"{W}/{out}")
    v = st.get(i, {}).get("verdict")
    k = "PASS" if v == "PASS" else "NATIVE" if i in native else "FAIL" if v else ("未审" if has else "NONE")
    size = Image.open(f"{W}/{out}").size if has else ""
    box = [round(x / 2.4) for x in m["box"]]
    print(f"{i} {k:6} {m['type']} {m['name']} 预览框{box} 图{size} {m['note']} {st.get(i,{}).get('issue','')}")
