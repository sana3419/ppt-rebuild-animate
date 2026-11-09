"""并行调 codex 把每个模块重绘成透明背景 PNG。可重复运行：已有合格结果的跳过。
用法: run.sh py run_codex.py [并发数] [只跑的页, 如 s05,s08]"""
import sys, os, json, subprocess, shutil, time, glob
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
CODEX = os.environ.get("CODEX", "codex")   # 由 env.sh 设置
N = int(sys.argv[1]) if len(sys.argv) > 1 else 15
ARG = sys.argv[2] if len(sys.argv) > 2 else ""
TYPES = set(ARG[6:].split(",")) if ARG.startswith("types:") else None
ONLY = set(ARG.split(",")) if ARG and ARG != "redo" and not TYPES else None
ONLY_REDO = len(sys.argv) > 2 and sys.argv[2] == "redo"
mods = [m for s, l in json.load(open(f"{W}/modules.json")).items() for m in l if not ONLY or s in ONLY]

HINT = {
 "照片": "这是一张照片/插图。保留照片画面本身（矩形或原有圆角外形），照片以外裁进来的边框、卡片底色、相邻元素一律去掉变透明；照片上叠加的文字标签也去掉，用合理的画面内容补全。",
 "图标": "这是一个图标。只保留图标图形本身，图标外的背景全部透明。",
 "卡片": "这是一个卡片/框体底板。只保留空的底板：形状、底色、描边、阴影、标题色条；里面嵌的照片、图标、小框、箭头、文字全部去掉（它们会单独提取），用底板底色填平；框体外部透明。底板内部必须100%不透明、颜色均匀，只有底板外轮廓以外是透明的——原图文字所在的位置也要用底板颜色填满。",
 "标题条": "这是一个标题条/横条底板。只保留空的条形底板（形状、配色、渐变），上面的文字、图标、照片、胶囊标签全部去掉并用底色填平；条形外部透明。底板内部必须100%不透明、颜色均匀，只有底板外轮廓以外是透明的——原图文字所在的位置也要用底板颜色填满。",
 "标签": "这是一个标签/胶囊/缎带底板。保留外形与配色，去掉所有文字；外部透明。底板内部必须100%不透明、颜色均匀，只有底板外轮廓以外是透明的——原图文字所在的位置也要用底板颜色填满。",
 "箭头": "这是一个箭头/连接线。只保留箭头本身，其余透明。",
 "徽章": "这是一个徽章/圆标/六边形标。保留外形、描边和配色，去掉里面的文字或数字；外部透明。底板内部必须100%不透明、颜色均匀，只有底板外轮廓以外是透明的——原图文字所在的位置也要用底板颜色填满。",
 "装饰": "这是一个装饰元素（线条/色条/角标等）。只保留该装饰本身，其余透明。",
 "图表": "这是一个图表/表格/时间轴。保留图形结构（线框、色块、节点），去掉所有文字和数字；外部透明。",
}

def prompt(m):
    p = (f"附图是从一页PPT截图里裁出来的一个模块：「{m['name']}」（类型：{m['type']}）。"
         f"裁图四周多留了一点余量，可能带进了相邻模块的边角。\n"
         f"请用你的内置图像生成/编辑能力重绘这一个模块，要求：\n"
         f"1. {HINT[m['type']]}\n"
         f"2. 去掉裁进来的相邻模块和所有文字（文字之后会在PPT里重新加）。去掉文字的地方要用周围的底色/画面自然填平，绝不能留下透明洞、黑斑、马赛克或涂抹残影。\n"
         f"3. 背景必须真透明（PNG RGBA，透明处 alpha=0），不要白底或棋盘格。\n"
         f"4. 构图、宽高比、配色、风格、线条粗细与原图一致，画面清晰，不添加任何新元素。\n")
    if m["note"]:
        p += f"补充说明：{m['note']}（“同款×N”只需画1个）。\n"
    p += ("完成后把最终图片复制为当前目录下的 result.png，用 python3 确认它是带 alpha 通道的 RGBA PNG，"
          "然后只回复 OK。透明边缘有少量杂点没关系（之后会统一清理），不要因此删除或反复重画，一次生成合格就保存。不要走需要API key的命令行备用方案。")
    return p

def outpath(m):
    return f"{W}/out/{m['id'][:3]}/" + os.path.basename(m["file"])

def check(path, m):
    try:
        im = Image.open(path)
        if im.mode != "RGBA": return "无alpha通道"
        a = im.getchannel("A")
        hist = a.histogram(); tot = sum(hist)
        clear = hist[0] / tot
        if clear < 0.02 and m["type"] not in ("照片", "卡片", "标题条", "图表"): return f"透明区域太少({clear:.1%})"
        if clear > (0.997 if m["type"] in ("箭头", "装饰") else 0.97): return "几乎全透明"
        return None
    except Exception as e:
        return f"打不开: {e}"

def trim(path):
    im = Image.open(path).convert("RGBA")
    a = im.getchannel("A").point(lambda v: 0 if v < 24 else v); im.putalpha(a)
    bb = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if bb: im.crop(bb).save(path)

def codex(wd, imgs, text, sandbox="workspace-write", tag="gen"):
    cmd = [CODEX, "exec", "-c", 'model_reasoning_effort="low"', "--skip-git-repo-check", "-s", sandbox, "-C", wd]
    for i in imgs: cmd += ["-i", i]
    try:
        r = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return None
    open(f"{wd}/{tag}_{int(time.time())}.log", "w").write(r.stdout[-20000:] + "\n---\n" + r.stderr[-8000:])
    return r.stdout

def preview(src, dst):
    """把透明结果铺到棋盘格上，审查员才看得出哪里透明"""
    im = Image.open(src).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); d = 24
    from PIL import ImageDraw
    dr = ImageDraw.Draw(bg)
    for y in range(0, im.size[1], d):
        for x in range(0, im.size[0], d):
            if (x // d + y // d) % 2: dr.rectangle((x, y, x + d - 1, y + d - 1), fill=(200, 200, 200, 255))
    bg.alpha_composite(im); bg.convert("RGB").save(dst)

def log(m, msg):
    with open(f"{W}/out/run.log", "a") as f: f.write(f"{time.strftime('%H:%M:%S')} {m['id']} {m['name']} {msg}\n")

def load_json(p, default):
    try: return json.load(open(p))
    except (FileNotFoundError, json.JSONDecodeError): return default

def prev_path(m):
    return f"{W}/out/_preview/{m['id'][:3]}/{m['id']}.png"

def _passed():
    st = {}
    for f in sorted(glob.glob(f"{W}/out/_review/*.json"), key=os.path.getmtime):
        for r in json.load(open(f)): st[r["id"]] = r["verdict"]
    return {i for i, v in st.items() if v == "PASS"}
PASSED = set()

def run(m, redo):
    """只生成，不审查。redo: {id: 审查意见}，在里面的强制重画"""
    op = outpath(m); pv = prev_path(m)
    os.makedirs(os.path.dirname(pv), exist_ok=True)
    if m["id"] not in redo and os.path.exists(op) and (not check(op, m) or m["id"] in PASSED):
        if not os.path.exists(pv): preview(op, pv)
        return m["id"], "跳过(已有)"
    wd = f"{W}/out/_work/{m['id']}"; os.makedirs(wd, exist_ok=True)
    t = time.time(); err = None
    text = prompt(m) + (f"\n上一版被审查退回，意见：{redo[m['id']]}\n请针对这些问题重画。" if m["id"] in redo else "")
    for attempt in range(2):
        res = f"{wd}/result.png"
        if os.path.exists(res): os.remove(res)
        codex(wd, [f"{W}/{m['file']}"], text)
        err = check(res, m) if os.path.exists(res) else "没有产出result.png"
        if not err:
            os.makedirs(os.path.dirname(op), exist_ok=True); shutil.copy(res, op); trim(op); preview(op, pv); break
    msg = f"{'生成OK' if not err else '生成失败: ' + err} {time.time()-t:.0f}s"
    log(m, msg)
    return m["id"], msg

if __name__ == "__main__":
    os.makedirs(f"{W}/out", exist_ok=True)
    with ThreadPoolExecutor(N) as ex:
        PASSED.update(_passed())
        redo = load_json(f"{W}/out/redo.json", {})
        if ONLY_REDO: mods = [m for m in mods if m['id'] in redo]
        if TYPES: mods = [m for m in mods if m['type'] in TYPES or m['id'] in redo]
        # 这一批真正要生成的，写给监视器和审查用
        todo = [m['id'] for m in mods if m['id'] in redo or not os.path.exists(outpath(m))]
        json.dump(todo, open(f"{W}/out/batch.json", "w"))
        for i in todo:
            pv = f"{W}/out/_preview/{i[:3]}/{i}.png"
            if os.path.exists(pv): os.remove(pv)
        res = list(ex.map(lambda m: run(m, redo), mods))
    bad = [r for r in res if "失败" in r[1]]
    print(f"完成 {len(res)-len(bad)}/{len(res)}，失败 {len(bad)}")
    for r in bad: print(*r)
