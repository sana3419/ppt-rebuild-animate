"""A4 文字核对：设计稿上读出的文字 vs 规划单。输出 design/文字核对.md，有缺失时退出码 1。
读出的文字来源（按优先级）：design/pages/pNN/ocr.json（OCR，列表或 {"lines":[...]}）→ design/review/pNN.json 的 transcript（审查 Agent 转写）。
用法：verify_text.py [p03,p13]"""
import sys, os, re, json, unicodedata, difflib
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P
import design_lib as D

PUNCT = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "「": '"', "」": '"', "『": '"', "』": '"',
                       "—": "-", "–": "-", "－": "-", "·": "·", "•": "·", "・": "·"})
def norm(s):
    s = unicodedata.normalize("NFKC", s).translate(PUNCT)
    return re.sub(r"[\s·|｜]+", "", s)  # 分隔点和竖线常被排版拆成换行，比对时忽略

def read_lines(pid):
    for f, key in ((P("design", "pages", pid, "ocr.json"), "lines"), (P("design", "review", f"{pid}.json"), "transcript")):
        if os.path.exists(f):
            d = json.load(open(f, encoding="utf8"))
            lines = d if isinstance(d, list) else d.get(key, [])
            keep = [l for l in lines if isinstance(l, str) or l.get("conf", 1) >= 0.75]   # 低置信度多是把窗格、纹理读成了字
            return [l if isinstance(l, str) else l.get("text", "") for l in keep], os.path.basename(f)
    return None, None

def best_match(need, hay):
    """在 hay 里找和 need 最像的一段，给出相似度和那段文字"""
    if not hay: return 0, ""
    n = len(need); best = (0, "")
    for i in range(0, max(1, len(hay) - n + 1)):
        seg = hay[i:i + n]; r = difflib.SequenceMatcher(None, need, seg).ratio()
        if r > best[0]: best = (r, seg)
    return best

def check(pid, pg, deck):
    lines, src = read_lines(pid)
    if lines is None: return None
    hay = norm("".join(lines))
    need = [pg["title"]] + list(pg.get("content", []))
    missing = []
    # 识别把并排的几栏读成交错的行，按顺序比对会误报；先整句找，找不到再按「字都在不在」比：缺字、错字照样查得出，行序不管
    pool = Counter(hay)
    for t in need:
        n = norm(t)
        if n in hay: pool.subtract(n); continue
        lack = [c for c, k in (Counter(n) - pool).items() for _ in range(k)]
        if lack:
            r, seg = best_match(n, hay)
            missing.append((t + f"（缺「{''.join(lack)}」）", r, seg))
        pool.subtract(n)
    planned = norm("".join(need + [pg.get("header", ""), pg.get("page_no", "")] + deck.get("footer", [])))
    extra = [c for c in hay if c not in planned and not unicodedata.category(c).startswith("P")]
    bans = [b for b in deck.get("bans", []) if norm(b) and norm(b) in hay]
    num = lambda xs: {n for x in xs for n in re.findall(r"\d+(?:\.\d+)?", norm(x))}  # 逐段找数字，免得相邻两段的数字拼成一个
    digits_plan = num(need + [pg.get("header", ""), pg.get("page_no", "")] + deck.get("footer", [])); digits_seen = num(lines)
    return dict(src=src, missing=missing, extra=extra, bans=bans, new_numbers=sorted(digits_seen - digits_plan))

def main():
    sel = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else None
    deck = D.plan()["deck"]; out = ["# 设计稿文字核对", "", "逐条检查规划单的标题和文字是否出现在设计稿上（去空白、统一全半角后比对）。", ""]
    bad = 0
    for pid, pg in D.pages().items():
        if sel and pid not in sel: continue
        r = check(pid, pg, deck)
        if r is None: out.append(f"## {pid} {pg['title']}\n- 尚无转写（缺 ocr.json / review/{pid}.json）\n"); continue
        ok = not r["missing"] and not r["bans"] and not r["new_numbers"]
        bad += not ok
        out.append(f"## {pid} {pg['title']} — {'✅ 通过' if ok else '❌ 需处理'}（来源 {r['src']}）")
        for t, ratio, seg in r["missing"]:
            out.append(f"- 缺失：「{t}」" + (f" — 稿上最接近「{seg}」（相似 {ratio:.0%}）" if ratio > 0.4 else " — 稿上找不到"))
        if r["new_numbers"]: out.append(f"- 规划单里没有的数字：{'、'.join(r['new_numbers'])}")
        if r["bans"]: out.append(f"- 出现禁止项：{'、'.join(r['bans'])}")
        if r["extra"]: out.append(f"- 新增字符 {len(r['extra'])} 个：{''.join(r['extra'][:40])}{'…' if len(r['extra']) > 40 else ''}")
        out.append("")
    open(P("design", "文字核对.md"), "w").write("\n".join(out))
    print("\n".join(out)); print(f"→ design/文字核对.md（{bad} 页需处理）")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
