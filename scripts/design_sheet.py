"""生成 design/设计稿总览.html：样张（按风格分组）+ 正式页，带审查结论、核对结果和提示词。用法：design_sheet.py"""
import sys, os, json, glob, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P, CFG
import design_lib as D

def card(rel_img, title, badges, prompt_path):
    pr = html.escape(open(prompt_path).read()) if os.path.exists(prompt_path) else ""
    img = f'<a href="{rel_img}"><img src="{rel_img}"></a>' if rel_img else '<div class="none">尚未生成</div>'
    return (f'<div class="c">{img}<div class="t">{html.escape(title)}</div><div>{"".join(badges)}</div>'
            f'<details><summary>提示词</summary><pre>{pr}</pre></details></div>')

def badge(text, kind): return f'<span class="b {kind}">{html.escape(text)}</span>'

def main():
    pgs = D.pages(); ok = D.approved(); redo = D.redo(); body = []
    sdirs = sorted(glob.glob(P("design", "samples", "*")))
    if sdirs:
        body.append("<h2>风格样张（选一个方向）</h2>")
        for sd in sdirs:
            s = os.path.basename(sd)
            try: label = D.style(s).get("label", s)
            except Exception: label = s
            cells = []
            for pid in D.plan()["deck"].get("sample_pages", []):
                img = os.path.join(sd, pid, "result.png")
                cells.append(card(os.path.relpath(img, P("design")) if os.path.exists(img) else None, f"{pid} {pgs[pid]['title']}", [],
                                  os.path.join(sd, pid, "prompt.txt")))
            body.append(f"<h3>{html.escape(s)} · {html.escape(label)}</h3><div class='g'>{''.join(cells)}</div>")
    body.append("<h2>正式页</h2><div class='g'>")
    for pid, pg in pgs.items():
        d = D.page_dir(pid); img = os.path.join(d, "result.png"); b = []
        if pid in ok: b.append(badge("已认可", "ok"))
        if pid in redo: b.append(badge("待重出：" + redo[pid][:40], "bad"))
        rv = P("design", "review", f"{pid}.json")
        if os.path.exists(rv):
            r = json.load(open(rv, encoding="utf8"))
            b.append(badge(f"审查 {r.get('verdict', '?')}", "ok" if r.get("verdict") == "PASS" else "bad"))
            b += [badge(i, "warn") for i in r.get("issues", [])[:4]]
        vs = len(glob.glob(os.path.join(d, "v*.png")))
        if vs > 1: b.append(badge(f"第 {vs} 版", "warn"))
        body.append(card(os.path.relpath(img, P("design")) if os.path.exists(img) else None, f"{pid} {pg['title']}", b,
                         os.path.join(d, "prompt.txt")))
    body.append("</div>")
    css = """body{font-family:'Microsoft YaHei',sans-serif;margin:16px;background:#f4f5f7;color:#222}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:14px}.c{background:#fff;border-radius:8px;padding:8px;box-shadow:0 1px 3px #0002}
img{width:100%;border-radius:4px}.none{aspect-ratio:16/9;background:#ddd;display:flex;align-items:center;justify-content:center;color:#777}
.t{font-weight:bold;margin:6px 0}.b{display:inline-block;font-size:12px;padding:1px 6px;border-radius:9px;margin:2px}
.ok{background:#d7f5dd}.bad{background:#fbd5d5}.warn{background:#fdf0c8}pre{white-space:pre-wrap;font-size:12px;background:#f7f7f7;padding:6px}"""
    name = CFG.get("name", "")
    open(P("design", "设计稿总览.html"), "w").write(
        f"<!doctype html><meta charset=utf-8><title>{html.escape(name)} 设计稿</title><style>{css}</style><h1>{html.escape(name)} · 设计稿总览</h1>"
        + "".join(body) + (f"<p>文字核对见 <a href='文字核对.md'>文字核对.md</a></p>" if os.path.exists(P("design", "文字核对.md")) else ""))
    print("→ design/设计稿总览.html")

if __name__ == "__main__":
    main()
