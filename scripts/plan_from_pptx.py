"""美化分支：从原 PPT 逐页取出文字，生成规划单初稿 design/plan.draft.json（不覆盖已有 plan.json）。
标题取字号最大的一段；其余段落按阅读顺序（先上后下、先左后右）放进 content。skeleton / weight / focus / move 留空，由主 Agent 按 design_rules.md 填。
用法：plan_from_pptx.py [原PPT路径，默认 project.json 的 source_pptx]"""
import sys, os, re, json
from collections import Counter
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.shapes import PP_PLACEHOLDER
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P, CFG

def walk(shs):
    for sh in shs:
        if sh.shape_type == 6: yield from walk(sh.shapes)
        else: yield sh

def para_size(para):
    sizes = [r.font.size for r in para.runs if r.font.size]
    return max(sizes) if sizes else Pt(18)

def is_title(t):
    """大号数字、章节号、英文章节标签不当标题"""
    return len(t) >= 4 and not re.fullmatch(r"[\d.%+\-–\s]+", t) and not t.upper().startswith("CHAPTER")

def main():
    src = sys.argv[1] if len(sys.argv) > 1 else P(CFG["source_pptx"])
    prs = Presentation(src); pages = []
    texts = [{para.text.strip() for sh in walk(s.shapes) if sh.has_text_frame for para in sh.text_frame.paragraphs} for s in prs.slides]
    cnt = Counter(t for ts in texts for t in ts if t)
    chrome = {t for t, n in cnt.items() if n >= max(3, len(prs.slides) * 0.4)}  # 每页重复的页脚
    for i, s in enumerate(prs.slides, 1):
        paras = []
        for sh in walk(s.shapes):
            if not sh.has_text_frame: continue
            for k, para in enumerate(sh.text_frame.paragraphs):
                t = para.text.strip()
                if t and t not in chrome: paras.append(((sh.top or 0) // 360000, sh.left or 0, k, para_size(para), t))
        paras.sort(key=lambda x: x[:3])
        page_no = next((p[4] for p in paras if p[4] in (f"{i:02d}", str(i))), "")
        paras = [p for p in paras if p[4] != page_no]
        ph = [para.text.strip() for sh in s.shapes if sh.is_placeholder and sh.has_text_frame
              and sh.placeholder_format.type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE) for para in sh.text_frame.paragraphs]
        ph = [t for t in ph if t]
        cand = [p for p in paras if is_title(p[4])] or paras
        # 版式里的标题占位符最可靠（占位符的字号继承自母版，读不到，按字号挑会挑错）；没有占位符再按字号挑
        title = ph[0] if ph else (max(cand, key=lambda x: x[3])[4] if cand else "")
        content = [p[4] for p in paras if p[4] != title]
        notes = s.notes_slide.notes_text_frame.text.strip() if s.has_notes_slide else ""
        pages.append(dict(id=f"p{i:02d}", header="", page_no=page_no, rhythm="", title=title, move="", relation="",
                          skeleton="", weight="", focus="", content=content, layout_notes="", images=[], source_notes=notes))
    deck = dict(branch="美化", audience="", intent="", outcome="", core_message="", delivery="", afterlife="",
                mode="", reading="presentation", footer=sorted(chrome), style="", style_refs=[], sample_pages=[], bans=[])
    os.makedirs(P("design"), exist_ok=True)
    out = P("design", "plan.draft.json")
    json.dump(dict(deck=deck, pages=pages), open(out, "w"), ensure_ascii=False, indent=1)
    print(f"→ {out}（{len(pages)} 页）；按 reference/design_rules.md 补全后另存为 design/plan.json")

if __name__ == "__main__":
    main()
