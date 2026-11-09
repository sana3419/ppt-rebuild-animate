import json, os
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
L = json.load(open(f"{W}/anim/lines_timed.json"))
fmt = lambda t: f"{int(t//3600):02d}:{int(t%3600//60):02d}:{int(t%60):02d},{int(round(t%1*1000)):03d}".replace(",1000", ",999")
out = []
for i, l in enumerate(L):
    st = max(0, l["start"] - 0.05)
    en = min(L[i + 1]["start"] - 0.05 if i + 1 < len(L) else l["end"] + 1.2, st + 6)
    en = max(en, l["end"] + 0.2) if i + 1 == len(L) else en
    out.append(f"{i+1}\n{fmt(st)} --> {fmt(en)}\n{l['text']}\n")
open(f"{W}/anim/字幕.srt", "w", encoding="utf8").write("\n".join(out))
print(len(out), "条")
