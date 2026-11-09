"""生成动画版底稿：按讲稿页序重排，每个讲述块合成一个组合（命名 Bnn），供 PowerPoint 加动画。
用法: run.sh py build_anim.py 输出.pptx（anim-ppt / anim 会自动调用）"""
import sys, os, json
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_ppt as bp
from assign import assign
ORDER = CFG["order"]
PAGE_NO = {k: tuple(v) for k, v in CFG.get("page_number_override", {}).items()}   # {页: [原页码文字, 新页码文字]}
_orig = bp.load_layout
def load_layout(s):
    L = _orig(s)
    if s in PAGE_NO:
        old, new = PAGE_NO[s]
        L.ITEMS = [(it[0], new) + tuple(it[2:]) if it[0] == "text" and it[1] == old and it[2][0] > 1500 else it for it in L.ITEMS]
    return L
bp.load_layout = load_layout
report = {}
def ibox(it):
    from assign import box
    return box(it)
def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
CONFLICTS = {}
MOVED = {}
def hook(slide, s, L, made):
    if getattr(L, "KEEP", False):    # 原样保留的页：不拆块，整页随翻页出现
        report[s] = {"blocks": []}; return
    _, cfg, owner = assign(s)
    blocks = cfg["blocks"]
    n = len(L.ITEMS)
    # 节点：每个块一个组合，每个底座元素各自一个节点
    # 大底板不留在底座：跟它范围内最早出场的那一块一起出来，避免翻页后先露出空框
    boxes0 = [ibox(it) for it in L.ITEMS]
    for i, it in enumerate(L.ITEMS):
        if i in owner or it[0] not in ("shape", "img", "panel"): continue
        x1, y1, x2, y2 = boxes0[i]
        if (x2 - x1) * (y2 - y1) < 1600 * 900 * 0.06 or y1 < 60 or y2 - y1 > 820: continue   # 只处理内容区的大底板（排除背景和标题条）
        inside = [owner[j] for j in owner if j != i and boxes0[j][0] >= x1 - 2 and boxes0[j][2] <= x2 + 2 and boxes0[j][1] >= y1 - 2 and boxes0[j][3] <= y2 + 2]
        if inside: owner[i] = min(inside); MOVED.setdefault(s, []).append((i, min(inside) + 1))
    node_of = {i: ("B", owner[i]) if i in owner else ("I", i) for i in range(n)}
    nodes = sorted(set(node_of.values()), key=lambda nd: min(i for i in range(n) if node_of[i] == nd))
    # 约束：原来 i 在 j 下面（i<j）且两者重叠、分属不同节点 → 节点(i) 必须在 节点(j) 下面
    boxes = [ibox(it) for it in L.ITEMS]
    after = {nd: set() for nd in nodes}
    for i in range(n):
        for j in range(i + 1, n):
            a, b = node_of[i], node_of[j]
            if a != b and overlap(boxes[i], boxes[j]): after[a].add(b)
    # 拓扑排序（有环时取最早出现的节点打破，并记录冲突）
    indeg = {nd: 0 for nd in nodes}
    for a in nodes:
        for b in after[a]: indeg[b] += 1
    seq, left, conf = [], list(nodes), []
    while left:
        ready = [nd for nd in left if indeg[nd] == 0]
        if not ready:
            nd = left[0]; conf.append(nd)
        else:
            nd = ready[0]
        seq.append(nd); left.remove(nd)
        for b in after[nd]:
            indeg[b] -= 1
    if conf: CONFLICTS[s] = conf
    names = {}
    tree = slide.shapes._spTree
    for nd in seq:
        if nd[0] == "B":
            bi = nd[1]
            shapes = [sh for i in range(n) if node_of[i] == nd for sh in made[i]]
            if not shapes: continue
            g = slide.shapes.add_group_shape(shapes); g.name = f"B{bi + 1:02d}"; names[bi] = g.name
        else:
            for sh in made[nd[1]]:
                el = sh._element; tree.remove(el); tree.append(el)   # 底座元素按排好的顺序移到最上
    report[s] = {"blocks": [{"name": b["name"], "group": names.get(bi), "cue": b.get("cue", ""), "effect": b.get("effect", "zoom")}
                            for bi, b in enumerate(blocks)]}
if __name__ == "__main__":
    out = sys.argv[1]
    bp.build(out, ORDER, order=ORDER, hook=hook)
    json.dump({"order": ORDER, "slides": report}, open(f"{W}/anim/anim_blocks.json", "w"), ensure_ascii=False, indent=1)
    print("ok", sum(len(v["blocks"]) for v in report.values()), "blocks")
    for k, v in CONFLICTS.items(): print("层次冲突", k, v)
    for k, v in MOVED.items(): print("大底板随块出场", k, v)
