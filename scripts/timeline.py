"""由讲述块 + 讲稿时间轴算出精确时间表 anim/timeline.json"""
import json, re, difflib, os
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
lines = json.load(open(f"{W}/anim/lines_timed.json"))
ab = json.load(open(f"{W}/anim/anim_blocks.json"))
norm = lambda t: re.sub(r'[^\w]', '', t)
LEAD = 0.2       # 画面比声音提前
STAGGER = 0.4    # 同一句触发多块时依次错开
SETTLE = 0.3     # 过渡结束到第一块弹出的间隔
from common import media_duration
AUDIO_END = media_duration()
CH = {sid: ci for ci, ch in enumerate(CFG["chapters"]) for sid in ch}   # 页 → 章节序号
def trans_for(prev, cur):
    """同章节用甩镜，跨章节用冲焦（可在 project.json 的 transitions 里改）"""
    t = CFG.get("transitions", {})
    if CH.get(prev) == CH.get(cur): return tuple(t.get("same_chapter", ["Whip", 0.45]))
    return tuple(t.get("new_chapter", ["CrossZoom", 0.6]))
p = 0
slides = []
for k, s in enumerate(ab["order"], 1):
    blocks = []; prev_t = None
    for b in ab["slides"][s]["blocks"]:
        if not b["group"]: continue
        best, bi = 0, None
        for i in range(max(0, p - 2), min(len(lines), p + 45)):
            r = difflib.SequenceMatcher(None, norm(b["cue"]), norm(lines[i]["text"])).ratio()
            if r > best + 1e-9: best, bi = r, i
        if best >= 0.55:
            t = lines[bi]["start"] - LEAD; p = max(p, bi)
        else:
            t = (prev_t or 0) + 0.6; print("未匹配", s, b["name"], b["cue"])
        if prev_t is not None and t < prev_t + STAGGER: t = prev_t + STAGGER
        blocks.append({**b, "t": round(t, 2), "line": bi}); prev_t = t
    slides.append({"slide": s, "pos": k, "blocks": blocks})
# 页面时间：S=过渡开始，D=过渡时长；块延时相对过渡结束
for k, sl in enumerate(slides):
    name, D = (None, 0.0) if k == 0 else trans_for(slides[k - 1]["slide"], sl["slide"])
    first = sl["blocks"][0]["t"] if sl["blocks"] else 0
    S = 0.0 if k == 0 else first - SETTLE - D
    sl.update(trans=name, D=D, S=round(S, 2))
for k, sl in enumerate(slides):
    if k > 0:   # 上一页的块必须在翻页前 0.8 秒出完；太紧的往前挪（不早于它前一块 +0.25 秒）
        pb = slides[k - 1]["blocks"]
        for j in range(len(pb) - 1, -1, -1):
            lim = sl["S"] - 0.8 - (len(pb) - 1 - j) * 0.25
            if pb[j]["t"] > lim:
                print("提前", slides[k - 1]["slide"], pb[j]["name"], pb[j]["t"], "->", round(lim, 2)); pb[j]["t"] = round(lim, 2)
    nxt = slides[k + 1]["S"] if k + 1 < len(slides) else AUDIO_END + 1.0
    sl["advance"] = round(nxt - (sl["S"] + sl["D"]), 2)   # 过渡结束后停留多久翻页
    for b in sl["blocks"]: b["delay"] = max(0.0, round(b["t"] - (sl["S"] + sl["D"]), 2))
json.dump(slides, open(f"{W}/anim/timeline.json", "w"), ensure_ascii=False, indent=1)
json.dump({"audio_end": AUDIO_END}, open(f"{W}/anim/meta.json", "w"))
for sl in slides:
    print(f"第{sl['pos']:2d}页 {sl['slide']} 翻页于{sl['S']:6.1f}s 过渡{sl['trans']}({sl['D']}) 停留{sl['advance']:5.1f}s 块:", " ".join(f"{b['t']:.1f}" for b in sl["blocks"]))
