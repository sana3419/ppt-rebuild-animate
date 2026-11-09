"""C 段：把讲述块动画和翻页转场直接写进 PPTX（p:timing / p:transition），不经 PowerPoint，几秒完成。
输入：分组版 PPTX（build_anim.py 产出，每块是名为 Bnn 的组合）+ anim/anim_blocks.json（块顺序与效果）。
模式 click：每块点一下弹出（现场放映用）；chain：每页点一下，本页各块按顺序自动依次弹出（上一块出完隔 GAP ms 出下一块）。效果按块的 effect：
  zoom/photo → 缩放淡入；wipe/arrow/grow → 从左擦除；wheel → 轮子；fade → 淡入；pop → 缩放淡入后放大强调一次
转场：同章节 push（推入），跨章节 zoom（缩放），第一页 fade。章节按 project.json 的 chapters。
动画结构参照 PowerPoint 自己生成的预设（presetID：淡入 10、擦除 22、轮子 21、缩放淡入 53、放大/缩小 6）。
用法：pptx_timing.py 输入.pptx 输出.pptx [--chain]"""
import sys, os, json
from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG

PNS = "http://schemas.openxmlformats.org/presentationml/2006/main"
GAP = 150
DUR = {"zoom": 350, "photo": 400, "wipe": 300, "arrow": 250, "grow": 450, "wheel": 800, "fade": 250, "pop": 350}

class Ids:
    def __init__(self): self.n = 2
    def __call__(self): self.n += 1; return self.n

def tgt(spid): return f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'

def visible(ids, spid):
    return (f'<p:set><p:cBhvr><p:cTn id="{ids()}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>{tgt(spid)}'
            f'<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>')

def filt(ids, spid, f, dur):
    return f'<p:animEffect transition="in" filter="{f}"><p:cBhvr><p:cTn id="{ids()}" dur="{dur}"/>{tgt(spid)}</p:cBhvr></p:animEffect>'

def grow_from_zero(ids, spid, attr, dur):
    return (f'<p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="{ids()}" dur="{dur}" fill="hold"/>{tgt(spid)}'
            f'<p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst>'
            f'<p:tav tm="0"><p:val><p:fltVal val="0"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#{attr}"/></p:val></p:tav></p:tavLst></p:anim>')

def entrance(ids, spid, effect, node):
    """返回一个进入效果 cTn（nodeType = clickEffect / withEffect / afterEffect）和时长 ms"""
    d = DUR.get(effect, 350)
    if effect in ("wipe", "arrow", "grow"): pid, sub, body = 22, 8, filt(ids, spid, "wipe(left)", d)
    elif effect == "wheel": pid, sub, body = 21, 1, filt(ids, spid, "wheel(1)", d)
    elif effect == "fade": pid, sub, body = 10, 0, filt(ids, spid, "fade", d)
    else: pid, sub, body = 53, 16, grow_from_zero(ids, spid, "ppt_w", d) + grow_from_zero(ids, spid, "ppt_h", d) + filt(ids, spid, "fade", d)
    cid = ids()
    return (f'<p:cTn id="{cid}" presetID="{pid}" presetClass="entr" presetSubtype="{sub}" fill="hold" grpId="0" nodeType="{node}">'
            f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{visible(ids, spid)}{body}</p:childTnLst></p:cTn>'), d

def emphasis_pop(ids, spid):
    return (f'<p:cTn id="{ids()}" presetID="6" presetClass="emph" presetSubtype="0" autoRev="1" fill="hold" grpId="0" nodeType="afterEffect">'
            f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:animScale><p:cBhvr><p:cTn id="{ids()}" dur="150" fill="hold"/>'
            f'{tgt(spid)}</p:cBhvr><p:by x="108000" y="108000"/></p:animScale></p:childTnLst></p:cTn>')

def par(ids, delay, inner):
    return f'<p:par><p:cTn id="{ids()}" fill="hold"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>{inner}</p:childTnLst></p:cTn></p:par>'

def timing_xml(blocks, chain=False):
    """blocks: [(spid, effect)]；click：每块一次点击；chain：一次点击，其余块接在上一块之后"""
    ids = Ids(); clicks = ""; inner = ""; t = 0
    for i, (spid, eff) in enumerate(blocks):
        first = i == 0 or not chain
        ent, d = entrance(ids, spid, eff, "clickEffect" if first else "afterEffect")
        if first: t = 0
        inner += par(ids, t, f"<p:par>{ent}</p:par>")   # 每个效果 cTn 外面要再包一层 p:par，否则 PowerPoint 丢弃整段动画
        t += d
        if eff == "pop": inner += par(ids, t, f"<p:par>{emphasis_pop(ids, spid)}</p:par>"); t += 300
        t += GAP
        if not chain: clicks += par(ids, "indefinite", inner); inner = ""
    if chain and inner: clicks = par(ids, "indefinite", inner)
    return (f'<p:timing xmlns:p="{PNS}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
            f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>{clicks}</p:childTnLst></p:cTn>'
            f'<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
            f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
            f'</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')

def transition_xml(kind):
    body = {"fade": '<p:fade/>', "push": '<p:push dir="l"/>', "zoom": '<p:zoom/>'}[kind]
    spd = {"fade": "med", "push": "fast", "zoom": "med"}[kind]
    return f'<p:transition xmlns:p="{PNS}" spd="{spd}">{body}</p:transition>'

def chapter_of(s):
    for i, ch in enumerate(CFG.get("chapters") or []):
        if s in ch: return i
    return None

def main():
    chain = "--chain" in sys.argv
    src, dst = [a for a in sys.argv[1:] if not a.startswith("--")][:2]
    meta = json.load(open(f"{W}/anim/anim_blocks.json", encoding="utf8"))
    order = meta["order"]; prs = Presentation(src); n_fx = 0
    for k, (slide, s) in enumerate(zip(prs.slides, order)):
        names = {sh.name: sh.shape_id for sh in slide.shapes}
        blocks = [(names[b["group"]], b.get("effect") or "zoom") for b in meta["slides"].get(s, {}).get("blocks", []) if b.get("group") in names]
        sld = slide._element
        for tag in ("p:transition", "p:timing"):
            for el in sld.findall(qn(tag)): sld.remove(el)
        for el in sld.findall("{http://schemas.openxmlformats.org/markup-compatibility/2006}AlternateContent"):
            if el.find(".//" + qn("p:transition")) is not None: sld.remove(el)   # 原稿里 p14 扩展转场
        prev = order[k - 1] if k else None
        kind = "fade" if not k else ("push" if chapter_of(s) is not None and chapter_of(s) == chapter_of(prev) else "zoom")
        cm = sld.find(qn("p:clrMapOvr"))
        pos = list(sld).index(cm) + 1 if cm is not None else 1
        sld.insert(pos, etree.fromstring(transition_xml(kind)))
        if blocks:
            tm = etree.fromstring(timing_xml(blocks, chain))
            for i, c in enumerate(tm.iter(qn("p:cTn")), 1): c.set("id", str(i))   # PowerPoint 要求 cTn 编号按文档顺序递增，否则整段动画被丢弃
            sld.insert(pos + 1, tm); n_fx += len(blocks)
    prs.save(dst)
    print(f"写入 {len(prs.slides)} 页转场、{n_fx} 个动画（{'每页点一下依次弹出' if chain else '每块点一下'}）→ {dst}")

if __name__ == "__main__":
    main()
