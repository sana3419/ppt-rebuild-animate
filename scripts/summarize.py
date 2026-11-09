"""汇总 out/_review/*.json → 每个模块最终状态；退回的分成 Codex重画(redo.json) 和 PPT原生重做(native.json)"""
import json, os, glob
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
M = {m["id"]: m for l in json.load(open(f"{W}/modules.json")).values() for m in l}
# 按文件修改时间从旧到新覆盖，后审的结论为准
st = {}
for f in sorted(glob.glob(f"{W}/out/_review/*.json"), key=os.path.getmtime):
    for r in json.load(open(f)):
        st[r["id"]] = r
NATIVE_TYPES = {"卡片", "标题条", "标签", "徽章", "装饰"}
NATIVE_IDS = {"s15-06", "s09-16"}  # 环形图用PPT图表；χ²用圆+文字
redo, native = {}, {}
for i, r in st.items():
    if r["verdict"] == "PASS": continue
    m = M[i]
    if m["type"] in NATIVE_TYPES or i in NATIVE_IDS or "页码" in m["name"]:
        native[i] = r.get("issue", r["verdict"])
    else:
        redo[i] = r.get("issue", r["verdict"])
json.dump(redo, open(f"{W}/out/redo.json", "w"), ensure_ascii=False, indent=1)
json.dump(native, open(f"{W}/out/native.json", "w"), ensure_ascii=False, indent=1)
exists = lambda m: os.path.exists(f"{W}/out/{m['id'][:3]}/" + os.path.basename(m["file"]))
passed = [i for i, r in st.items() if r["verdict"] == "PASS"]
unreviewed = [i for i, m in M.items() if exists(m) and i not in st]
missing = [i for i, m in M.items() if not exists(m)]
from collections import Counter
print("通过", len(passed), "| Codex重画", len(redo), "| PPT原生", len(native), "| 未审", len(unreviewed), "| 未生成", len(missing))
print("Codex重画:", sorted(redo))
print("PPT原生:", sorted(native))
print("未审:", unreviewed)
print("未生成按类型:", Counter(M[i]["type"] for i in missing))
