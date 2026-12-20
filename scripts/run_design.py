"""A3：并行调 Codex 生成整页设计稿（只生成，不审查；审查交给 Agent）。
用法（项目目录下）：
  run_design.py samples [风格1,风格2] [-n 并发]   每个候选风格出 deck.sample_pages 的样张 → design/samples/<风格>/pNN/
  run_design.py pages [p03,p05] [-n 并发]         正式页 → design/pages/pNN/；已认可的页永不重出
  加 --dry 只写 prompt.txt 不调 Codex；加 --force 已有结果也重出（已认可的页仍跳过）
redo.json 里的页会强制重出并附上审查意见，成功后从 redo.json 移除。日志出现额度上限立即停止派发。"""
import sys, os, json, shutil, subprocess, threading, time, glob, argparse
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P
import design_lib as D
import imgbackend as B

CODEX = os.environ.get("CODEX", "codex")   # 由 env.sh 设置
LIMIT_WORDS = ("usage limit", "rate limit", "quota", "额度")
STOP = threading.Event()

def check(path):
    try:
        w, h = Image.open(path).size
    except Exception as e:
        return f"打不开：{e}"
    if not 1.6 <= w / h <= 1.9: return f"比例不是 16:9（{w}×{h}）"
    if w < 1200: return f"分辨率太低（{w}×{h}）"
    return None

def codex(wd, imgs, text):
    cmd = [CODEX, "exec", "-c", 'model_reasoning_effort="low"', "--skip-git-repo-check", "-s", "workspace-write", "-C", wd]
    for i in imgs: cmd += ["-i", i]
    try:
        r = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=1200)  # 提示词走标准输入，-i 会吞掉后面的参数
        out = r.stdout[-20000:] + "\n---\n" + r.stderr[-8000:]
    except subprocess.TimeoutExpired:
        out = "超时"
    open(os.path.join(wd, f"log_{time.strftime('%m%d_%H%M%S')}.txt"), "w").write(out)
    # 同一行里既有 error 又有额度字样才算额度用完（Codex 读到的文档里本身就可能有「额度」二字）
    if any("error" in l and any(k in l for k in LIMIT_WORDS) for l in out.lower().splitlines()):
        STOP.set()
    return out

def job(pid, sample_style, note, dry):
    pg = D.pages()[pid]; deck = D.plan()["deck"]; st = D.style(sample_style)
    wd = D.page_dir(pid, sample_style); os.makedirs(wd, exist_ok=True)
    refs = [r for r in D.ref_images(pg, deck, sample_style) if os.path.abspath(r[0]) != os.path.abspath(os.path.join(wd, "result.png"))]
    missing = [r for r, _ in refs if not os.path.exists(r)]
    if missing: return pid, f"缺附图：{missing}"
    text = D.build_prompt(pg, st, deck, refs, note)
    open(os.path.join(wd, "prompt.txt"), "w").write(text)
    if dry: return pid, "已写 prompt.txt"
    if STOP.is_set(): return pid, "未生成（额度上限，已停止派发）"
    t = time.time(); res = os.path.join(wd, "result.png")
    if B.AGENT:
        if not B.fresh(wd, [r for r, _ in refs], text):
            B.prepare(wd, [r for r, _ in refs], text); return pid, B.PENDING
    else:
        if os.path.exists(res): os.remove(res)
        codex(wd, [r for r, _ in refs], text)
    err = check(res) if os.path.exists(res) else ("额度上限" if STOP.is_set() else "没有产出 result.png")
    if err: return pid, f"失败：{err}"
    n = len(glob.glob(os.path.join(wd, "v*.png"))) + 1
    shutil.copy(res, os.path.join(wd, f"v{n}.png"))
    if B.AGENT: B.complete(wd)
    return pid, f"OK v{n} {time.time() - t:.0f}s"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["samples", "pages"])
    ap.add_argument("ids", nargs="?", default="")
    ap.add_argument("-n", type=int, default=8)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    deck = D.plan()["deck"]; redo = D.redo(); ok_pages = D.approved()
    sel = set(a.ids.split(",")) if a.ids else None
    jobs = []
    if a.what == "samples":
        styles = sorted(sel) if sel else [os.path.basename(f)[:-5] for f in sorted(glob.glob(P("design", "styles", "*.json")))]
        for s in styles:
            for pid in deck["sample_pages"]:
                done = os.path.exists(os.path.join(D.page_dir(pid, s), "result.png"))
                if a.dry or a.force or not done or (B.AGENT and B.fresh(D.page_dir(pid, s))): jobs.append((pid, s, None))
    else:
        for pid in D.pages():
            if sel and pid not in sel: continue
            if pid in ok_pages: print(f"{pid} 已认可，跳过"); continue
            done = os.path.exists(os.path.join(D.page_dir(pid), "result.png"))
            if a.dry or a.force or pid in redo or not done or (B.AGENT and B.fresh(D.page_dir(pid))): jobs.append((pid, None, redo.get(pid)))
    if not jobs: print("没有要生成的页"); return
    print(f"{'写提示词' if a.dry else '生成'} {len(jobs)} 张，并发 {a.n}")
    with ThreadPoolExecutor(a.n) as ex:
        res = list(ex.map(lambda j: (j, job(j[0], j[1], j[2], a.dry)), jobs))
    for (pid, s, note), (_, msg) in res:
        print(f"{s + '/' if s else ''}{pid}: {msg}")
        if not s and note and msg.startswith("OK"): redo.pop(pid, None)
    json.dump(redo, open(P("design", "redo.json"), "w"), ensure_ascii=False, indent=1)
    if STOP.is_set(): print("⚠ 日志出现额度上限，已停止。恢复额度后重跑同一命令即可续上。")

if __name__ == "__main__":
    main()
