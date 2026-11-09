"""列出某页原PPT的全部文字（按文本框、段落）和字体，坐标为1600×900预览坐标。用法: run.sh py dump_text.py s05"""
import sys
from pptx import Presentation
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P, CFG
p = Presentation(P(CFG["source_pptx"]))
k = 1600 / p.slide_width
s = p.slides[int(sys.argv[1][1:]) - 1]
def walk(shs):
    for sh in shs:
        if sh.shape_type == 6: yield from walk(sh.shapes)
        else: yield sh
for sh in walk(s.shapes):
    if not sh.has_text_frame or not sh.text_frame.text.strip(): continue
    b = [round(v * k) for v in (sh.left, sh.top, sh.left + sh.width, sh.top + sh.height)]
    print(f"== 文本框 {sh.shape_id} 位置{b}")
    for para in sh.text_frame.paragraphs:
        if not para.text.strip(): continue
        f = para.runs[0].font
        try: col = f.color.rgb
        except Exception: col = None
        print(f"   {para.text!r}  {f.size.pt if f.size else '?'}pt 粗{f.bold} {f.name} 色{col}")
