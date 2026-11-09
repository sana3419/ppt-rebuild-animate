"""batch.json 里某页的模块全部有了结果（成功或失败）就输出 SLIDE_READY sNN id1,id2..."""
import json, os, time, sys
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
marker = sys.argv[1]
todo = json.load(open(f"{W}/out/batch.json"))
by = {}
for i in todo: by.setdefault(i[:3], []).append(i)
seen = set()
while len(seen) < len(by):
    log = open(f"{W}/out/run.log").read(); log = log[log.rfind(marker):]
    for s, ids in sorted(by.items()):
        if s not in seen and all(f" {i} " in log for i in ids):
            seen.add(s); print("SLIDE_READY", s, ",".join(ids), flush=True)
    time.sleep(20)
print("ALL_DONE", flush=True)
