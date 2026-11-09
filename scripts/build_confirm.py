"""生成 anim/分组确认.html：每页分组图 + 块清单（名称、触发句、开讲时间、效果、包含的文字）。
没有录音（C 段只做动画版 PPT）时不显示时间；有 anim/lines_timed.json（D 段）时显示开讲秒数。"""
import os, json, html, re, difflib, importlib.util, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assign import assign, draw, COL
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
lines = json.load(open(f"{W}/anim/lines_timed.json")) if os.path.exists(f"{W}/anim/lines_timed.json") else []
norm = lambda t: re.sub(r'[^\w]', '', t)
def cue_time(cue):
    best, bt = 0, None
    for l in lines:
        r = difflib.SequenceMatcher(None, norm(cue), norm(l['text'])).ratio()
        if r > best: best, bt = r, l['start']
    return bt if best >= 0.6 else None
EFF = {"zoom": "缩放弹出", "wipe": "从左擦除", "photo": "照片放大淡入", "arrow": "箭头擦除", "pop": "数字弹出强调", "grow": "生长", "wheel": "环形转出", "fade": "快速淡入"}
ORDER = CFG["order"]   # 动画版页序（以讲稿为准）
out = ['<!doctype html><meta charset="utf-8"><title>动画分组确认</title><style>',
       'body{font-family:"Microsoft YaHei",sans-serif;margin:16px;background:#f4f5f6;color:#222}',
       'h2{margin:30px 0 8px;border-left:6px solid #1f5e45;padding-left:8px}img{max-width:100%;border:1px solid #ccc}',
       'table{border-collapse:collapse;background:#fff;width:100%;margin-top:6px}td,th{border:1px solid #ddd;padding:4px 8px;font-size:14px;vertical-align:top}',
       'th{background:#1f5e45;color:#fff}.sw{display:inline-block;width:14px;height:14px;border-radius:3px;vertical-align:middle}.note{color:#a33}</style>',
       '<h1>动画分组确认</h1><p>每页：同一颜色 = 同一块，会作为整体一次弹出；左上角数字 = 出场顺序；没上色的 = 底座（随翻页一起出现）。有录音时，时间是开讲该句的秒数。</p>']
tot_b = tot_e = 0
for pos, s in enumerate(ORDER, 1):
    if not os.path.exists(f"{W}/anim/groups/{s}.json") and not getattr(__import__("build_ppt").load_layout(s), "KEEP", False):
        out.append(f'<h2>第{pos}页（{s}）</h2><p class=note>尚未分组</p>'); continue
    m, cfg, owner = assign(s); draw(s, m, cfg, owner)
    base = [i for i in range(len(m.ITEMS)) if i not in owner]
    tot_b += len(cfg["blocks"]); tot_e += len(m.ITEMS)
    out.append(f'<h2>第{pos}页（{s}）· {len(cfg["blocks"])} 块 · 元素 {len(m.ITEMS)} 个（底座 {len(base)}）</h2>')
    out.append(f'<img src="分组图/{s}.jpg">')
    out.append('<table><tr><th>#</th><th>块</th><th>触发句（讲稿）</th><th>时间</th><th>效果</th><th>元素数</th><th>块内文字</th></tr>')
    for bi, b in enumerate(cfg["blocks"]):
        ids = sorted(i for i, o in owner.items() if o == bi)
        txt = "／".join(m.ITEMS[i][1].replace("\n", "") for i in ids if m.ITEMS[i][0] == "text")
        t = cue_time(b.get("cue", "")); c = COL[bi % len(COL)]
        note = f'<br><span class=note>{html.escape(b["note"])}</span>' if b.get("note") else ""
        out.append(f'<tr><td><span class=sw style="background:rgb{c}"></span> {bi+1}</td><td>{html.escape(b["name"])}{note}</td>'
                   f'<td>{html.escape(b.get("cue",""))}</td><td>{"%.1f" % t if t is not None else "?"}</td><td>{EFF.get(b.get("effect"), b.get("effect"))}</td>'
                   f'<td>{len(ids)}</td><td>{html.escape(txt[:160])}</td></tr>')
    btxt = "／".join(m.ITEMS[i][1].replace("\n", "") for i in base if m.ITEMS[i][0] == "text")
    out.append(f'<tr><td>底座</td><td colspan=2>{html.escape(cfg.get("base_note",""))}</td><td></td><td>随翻页</td><td>{len(base)}</td><td>{html.escape(btxt[:160])}</td></tr></table>')
out.insert(6, f'<p>共 {len(ORDER)} 页、{tot_e} 个元素、{tot_b} 个讲述块。</p>')
open(f"{W}/anim/分组确认.html", "w", encoding="utf8").write("\n".join(out))
print("ok", tot_b, tot_e)
