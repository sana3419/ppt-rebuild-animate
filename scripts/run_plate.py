"""B 段：以已认可的设计稿为参考，让 Codex 出「纯背景层」和「色键对象板」（只生成，审查交给 Agent）。
用法（项目目录下）：
  run_plate.py base p03[,p05] [-n 并发] [--force]       → design/pages/pNN/base.png    去掉文字、卡片、图标、照片后的背景
  run_plate.py plate p03 [--force]                      → design/pages/pNN/plate.png   只留 design/pages/pNN/plate.txt 列出的对象，其余纯键色
  run_plate.py real p03[,p05] [--force]                 → design/pages/pNN/base.png    按 real.txt 的场景描述重拍一张写实背景（旧 base 只参考构图），旧图留作 base-v1.png
  base 可配 design/pages/pNN/base.txt 写本页额外要求（如 AI 生成的场景图留在背景里、真实照片去掉换原图）
  加 --dry 只写提示词。对象板生成后自动用 key_slice.py 切成 layers/pNN/*.png + pieces.json。
plate.txt：第一行可写「键色 0000FF」（默认 00FF00，选对象里没有的颜色），其后每行一个要保留的对象（写清位置和样子）。"""
import sys, os, glob, shutil, subprocess, argparse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P, SKILL
import run_design as R
import imgbackend as B

BASE = """附图是一页已定稿的 PPT 设计稿（1920×1080）。请用你的内置图像编辑能力，以它为底稿生成这一页的【纯背景层】：
- 去掉：所有文字和数字（含页眉、页码、页脚）；所有卡片、面板、表格、色带、按钮、胶囊标签；所有图标、连线、箭头、节点、分隔线；所有照片和截图及其边框、遮罩。
- 保留并补全：背景本身（夜空、城市灯光、远山、底部铁轨与金色光线等）。被去掉的区域按周围背景自然延续补全，不留下卡片轮廓、阴影、光晕或文字的残迹。
- 构图、透视、位置、光影、色调与原图完全一致；不新增任何物体，不重新设计画面。
- 画面上不要任何文字、字母、数字、符号、水印。
- 输出 1920×1080。完成后把图片保存为当前目录下的 result.png，只回复 OK。不要走需要 API key 的命令行备用方案。"""

PLATE = """附图是一页已定稿的 PPT 设计稿（1920×1080）。请用你的内置图像编辑能力，以它为底稿生成一张【色键对象板】。
最重要的规则：除了下面列出的对象，画面其余所有地方都必须是一种纯色 #{key}（RGB 完全一致的平涂，没有渐变、纹理、阴影、暗角）。
只保留这些对象，位置、大小、角度、颜色、光效与原图完全一致，不移动、不缩放、不重画成别的样子：
{objs}
- 背景、文字、卡片、面板、照片、连线一律不要，全部变成纯色 #{key}；对象自带的外发光可以保留，但不要给对象垫底板或白卡。
- 对象本身不能含有 #{key} 这种颜色；对象之间至少隔开 20 像素的纯色。
- 画面上不要额外的文字、字母、数字、水印。
- 输出 1920×1080。再强调一次：除列出的对象外，全部是纯色 #{key}。完成后保存为当前目录下的 result.png，只回复 OK。不要走需要 API key 的命令行备用方案。"""

REAL = """附图是这页 PPT 现在的背景图，只用来参考构图：地平线高度、主体位置、上方和左侧留给文字的大片暗部。不要学它的光效、颜色和质感。
请重新生成一张写实的背景照片。
{realism}
本页画面：{scene}
- 画面上不要任何文字、字母、数字、标识、水印。
- 输出 1920×1080。完成后保存为当前目录下的 result.png，只回复 OK。不要走需要 API key 的命令行备用方案。"""

def job(kind, pid, force, dry):
    d = P("design", "pages", pid); ref = os.path.join(d, "result.png"); out = os.path.join(d, f"{kind}.png")
    if kind == "real":
        out = os.path.join(d, "base.png"); ref = os.path.join(d, "base-v1.png")   # 构图永远参考最初那张
        if not os.path.exists(ref): ref = out
        if os.path.exists(os.path.join(d, "base-v1.png")) and not force: return pid, "已重拍过（base-v1.png 是旧图），加 --force 再出"
        if not os.path.exists(os.path.join(d, "real.txt")): return pid, "缺 real.txt（写本页场景：主体、位置、天空占比）"
    elif os.path.exists(out) and not force: return pid, f"已有 {kind}.png，跳过"
    key = "00FF00"
    if kind == "real":
        import design_lib as D
        text = REAL.format(realism=D.REALISM, scene=open(os.path.join(d, "real.txt"), encoding="utf8").read().strip())
    elif kind == "base":
        text = BASE; extra = os.path.join(d, "base.txt")   # 本页额外要求，如「保留上部的书桌场景」
        if os.path.exists(extra): text += "\n本页额外要求：\n" + open(extra, encoding="utf8").read().strip()
    else:
        spec = os.path.join(d, "plate.txt")
        if not os.path.exists(spec): return pid, "缺 plate.txt（列出要保留的对象）"
        lines = [l.strip() for l in open(spec, encoding="utf8") if l.strip()]
        if lines and lines[0].startswith("键色"): key = lines.pop(0).split()[-1].lstrip("#").upper()
        text = PLATE.format(key=key, objs="\n".join(f"- {l}" for l in lines))
    wd = os.path.join(d, f"_{kind}"); os.makedirs(wd, exist_ok=True)
    open(os.path.join(wd, "prompt.txt"), "w").write(text)
    if dry: return pid, "已写提示词"
    res = os.path.join(wd, "result.png")
    if B.AGENT:
        if not B.fresh(wd, [ref], text):
            B.prepare(wd, [ref], text); return pid, B.PENDING
    else:
        if os.path.exists(res): os.remove(res)
        R.codex(wd, [ref], text)
    err = R.check(res) if os.path.exists(res) else ("额度上限" if R.STOP.is_set() else "没有产出 result.png")
    if err: return pid, f"失败：{err}"
    n = len(glob.glob(os.path.join(wd, "v*.png"))) + 1
    shutil.copy(res, os.path.join(wd, f"v{n}.png"))
    if B.AGENT: B.complete(wd)
    if kind == "real":
        old = os.path.join(d, "base-v1.png")
        if not os.path.exists(old): shutil.copy(out, old)
        from PIL import Image
        Image.open(res).convert("RGB").resize((1920, 1080)).save(out); return pid, f"OK v{n}（旧图 base-v1.png）"
    shutil.copy(res, out)
    if kind == "plate":
        r = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "key_slice.py"), out, P("layers", pid), "--key", key],
                           capture_output=True, text=True)
        return pid, f"OK v{n}；" + (r.stdout.strip() or r.stderr.strip()[-300:])
    return pid, f"OK v{n}"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["base", "plate", "real"]); ap.add_argument("ids")
    ap.add_argument("-n", type=int, default=6); ap.add_argument("--force", action="store_true"); ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    ids = a.ids.split(",")
    with ThreadPoolExecutor(a.n) as ex:
        for pid, msg in ex.map(lambda p: job(a.kind, p, a.force, a.dry), ids): print(f"{pid}: {msg}")
    if R.STOP.is_set(): print("⚠ 日志出现额度上限，已停止。")

if __name__ == "__main__":
    main()
