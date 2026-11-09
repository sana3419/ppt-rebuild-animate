"""B 段：识别设计稿上的文字位置，并对到规划单原文上（文字一律用原文，识别结果只用来定位、估字号、取颜色）。
用法：ocr_page.py p03[,p05]   → design/pages/pNN/ocr.json
  lines：每行 {text, conf, box(1600×900 预览坐标), size_pt, color}
  items：规划单每条文字 {i, text, box, lines, size_pt, color, ratio}；找不到的 box 为 null
  unmatched：没对上任何原文的识别行（多出来的字、素材图里的字）"""
import sys, os, json, re, difflib
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P
import design_lib as D
from verify_text import norm

PT_PER_PX = 960 / 1600          # 16:9 页面宽 960pt
CAP = 1.0                       # 字号 ≈ 识别框高度 × 1.0（按渲染结果校准：0.78 时普遍偏小 1.2–1.4 倍）

def text_color(im, box):
    """框内与背景反差最大的那批像素的中位色"""
    x1, y1, x2, y2 = [int(v) for v in box]
    a = np.asarray(im.crop((x1, y1, x2, y2)).convert("RGB")).reshape(-1, 3).astype(int)
    if len(a) < 4: return "FFFFFF"
    bgc = np.median(a, 0); d = np.abs(a - bgc).sum(1)
    sel = a[d >= np.percentile(d, 85)]
    return "%02X%02X%02X" % tuple(np.median(sel, 0).astype(int))

def ocr(path):
    from rapidocr_onnxruntime import RapidOCR
    im = Image.open(path).convert("RGB"); s = 1600 / im.width
    res, _ = RapidOCR()(path)
    lines = []
    for quad, t, c in res or []:
        xs = [p[0] for p in quad]; ys = [p[1] for p in quad]
        b = [min(xs), min(ys), max(xs), max(ys)]
        lines.append(dict(text=t, conf=round(float(c), 3), box=[round(v * s, 1) for v in b],
                          size_pt=round((b[3] - b[1]) * s * PT_PER_PX * CAP, 1), color=text_color(im, b)))
    return lines

def union(bs):
    return [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]

def match(items, lines):
    """每条原文找一组连续（按阅读顺序）的识别行，使拼起来与原文最像；一行只分给一条原文"""
    order = sorted(range(len(lines)), key=lambda j: (round(lines[j]["box"][1] / 12), lines[j]["box"][0]))
    used = set(); out = []
    # 长的原文先匹配，免得短词（如「我」「分」）抢走长句里的行
    for i in sorted(range(len(items)), key=lambda i: -len(norm(items[i]))):
        want = norm(items[i]); best = (0, None)
        for a in range(len(order)):
            if order[a] in used: continue
            got = ""
            for b in range(a, min(a + 6, len(order))):
                if order[b] in used: break
                got += norm(lines[order[b]]["text"])
                r = difflib.SequenceMatcher(None, want, got).ratio()
                if r > best[0]: best = (r, order[a:b + 1])
                if len(got) > len(want) * 1.5: break
        r, js = best
        if js and r >= 0.6:
            used.update(js); L = [lines[j] for j in js]
            out.append(dict(i=i, text=items[i], box=union([l["box"] for l in L]), lines=js, ratio=round(r, 2),
                            size_pt=max(l["size_pt"] for l in L), color=L[0]["color"]))
        else:
            out.append(dict(i=i, text=items[i], box=None, lines=[], ratio=round(r, 2)))
    return sorted(out, key=lambda x: x["i"]), [l for j, l in enumerate(lines) if j not in used]

def main():
    pages = D.pages(); deck = D.plan()["deck"]
    for pid in sys.argv[1].split(","):
        pg = pages[pid]; img = P("design", "pages", pid, "result.png")
        lines = ocr(img)
        items = [pg["title"]] + pg.get("content", []) + [x for x in (pg.get("header"), pg.get("page_no")) if x] \
                + (deck.get("footer", []) if pg.get("rhythm") != "anchor" else [])
        matched, extra = match(items, lines)
        json.dump(dict(lines=lines, items=matched, unmatched=extra), open(P("design", "pages", pid, "ocr.json"), "w"),
                  ensure_ascii=False, indent=1)
        miss = [m["text"] for m in matched if m["box"] is None]
        print(f"{pid}: 识别 {len(lines)} 行，对上 {len(matched) - len(miss)}/{len(matched)} 条原文"
              + (f"；没对上：{miss}" if miss else "") + (f"；多出的识别行 {len(extra)}" if extra else ""))

if __name__ == "__main__":
    main()
