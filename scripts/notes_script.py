"""从源 PPT 的备注生成 input/讲稿.txt：每页一段「# pNN」，其后每行一句（按 。！？；… 断句），给分组 Agent 和 D 段对齐用。
页序按 project.json 的 order；用法：notes_script.py [PPT 路径，默认 source_pptx]"""
import sys, os, re
from pptx import Presentation
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P, CFG
prs = Presentation(sys.argv[1] if len(sys.argv) > 1 else P(CFG["source_pptx"]))
order = CFG.get("order") or [f"p{i:02d}" for i in range(1, len(prs.slides) + 1)]
out = []
for s in order:
    sl = prs.slides[int(s[1:]) - 1]
    t = sl.notes_slide.notes_text_frame.text.strip() if sl.has_notes_slide else ""
    sents = [x.strip() for x in re.split(r"(?<=[。！？；])|(?<=…)(?![…。！？；])", re.sub(r"\s*\n\s*", "", t))
             if x.strip().strip("…")]   # 省略号「……」跟着前一句，不单独成行
    out += [f"# {s}"] + sents + [""]
open(P("input", "讲稿.txt"), "w").write("\n".join(out))
print(f"→ input/讲稿.txt（{sum(1 for l in out if l and not l.startswith('#'))} 句）")
