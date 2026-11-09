"""按 timeline.json 逐帧合成答辩动画视频（无声），输出到 stdout 交给 ffmpeg，或 --preview 时间点输出单帧。
用法:
  python compose.py 输出.mp4            合成整段（自动调用 ffmpeg 编码）
  python compose.py --frames 12.3 95.0  导出指定时刻的单帧 PNG（检查用）
"""
import sys, os, json, math, subprocess
import numpy as np
from PIL import Image

import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
ST = f"{W}/anim/states"
FPS = 30; WID, HEI = 1920, 1080
TL = json.load(open(f"{W}/anim/timeline.json"))
AUDIO_END = json.load(open(f"{W}/anim/meta.json"))["audio_end"]
DUR = {"wipe": 0.3, "arrow": 0.25, "grow": 0.45, "wheel": 0.8, "fade": 0.25, "photo": 0.4, "zoom": 0.35, "pop": 0.65}

def load(p):
    return np.asarray(Image.open(p).convert("RGB"), dtype=np.uint8)

def dilate(m, r):
    out = m.copy()
    for _ in range(r):
        o = out.copy()
        o[1:] |= out[:-1]; o[:-1] |= out[1:]; o[:, 1:] |= out[:, :-1]; o[:, :-1] |= out[:, 1:]
        out = o
    return out

# ---------- 预处理：每页每块的像素遮罩 ----------
SL = []
for sl in TL:
    k = sl["pos"]; n = len(sl["blocks"])
    states = [load(f"{ST}/p{k:02d}_{j:02d}.png") for j in range(n + 1)]
    blocks = []
    for j, b in enumerate(sl["blocks"], 1):
        d = np.abs(states[j].astype(np.int16) - states[j - 1].astype(np.int16)).max(axis=2) > 10
        if d.any():
            d = dilate(d, 3)
            ys, xs = np.nonzero(d); bb = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        else:
            bb = None
        blocks.append(dict(t=b["t"], eff=b["effect"], mask=d, bb=bb, j=j))
    SL.append(dict(S=sl["S"], D=sl["D"], trans=sl["trans"], states=states, blocks=blocks))
    print("预处理", k, n, file=sys.stderr)

def ease(u): return u * u * (3 - 2 * u)
def ease_out(u): return 1 - (1 - u) ** 3

def zoom_curve(u):          # 0.85 → 1.04 → 1.0 带轻微回弹
    if u < 0.7: return 0.85 + (1.04 - 0.85) * ease_out(u / 0.7)
    return 1.04 - 0.04 * ease((u - 0.7) / 0.3)

def paste_scaled(dst, src, mask, bb, s, alpha):
    """把 src 中 mask 部分以 bb 中心缩放 s 倍、透明度 alpha 合成到 dst 上"""
    x1, y1, x2, y2 = bb; cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    w, h = x2 - x1, y2 - y1
    patch = np.dstack([src[y1:y2, x1:x2], (mask[y1:y2, x1:x2] * 255).astype(np.uint8)])
    nw, nh = max(1, int(round(w * s))), max(1, int(round(h * s)))
    im = Image.fromarray(patch, "RGBA").resize((nw, nh), Image.BILINEAR)
    ox, oy = int(round(cx - nw / 2)), int(round(cy - nh / 2))
    a = np.asarray(im, dtype=np.float32)
    # 裁到画面内
    sx1, sy1 = max(0, -ox), max(0, -oy); dx1, dy1 = max(0, ox), max(0, oy)
    ww = min(nw - sx1, WID - dx1); hh = min(nh - sy1, HEI - dy1)
    if ww <= 0 or hh <= 0: return
    a = a[sy1:sy1 + hh, sx1:sx1 + ww]
    al = a[..., 3:4] / 255.0 * alpha
    reg = dst[dy1:dy1 + hh, dx1:dx1 + ww].astype(np.float32)
    dst[dy1:dy1 + hh, dx1:dx1 + ww] = (reg * (1 - al) + a[..., :3] * al).astype(np.uint8)

def apply_block(F, cur, b, u):
    """把块 b（像素来自 cur）按进度 u 叠到 F 上"""
    m = b["mask"]; bb = b["bb"]; e = b["eff"]
    if bb is None: return
    x1, y1, x2, y2 = bb
    if e in ("wipe", "arrow", "grow"):
        edge = x1 + (x2 - x1 + 40) * ease_out(u) - 20
        xs = np.arange(x1, x2)[None, :]
        al = np.clip((edge - xs) / 20.0, 0, 1)[..., None] * m[y1:y2, x1:x2, None]
        F[y1:y2, x1:x2] = (F[y1:y2, x1:x2] * (1 - al) + cur[y1:y2, x1:x2] * al).astype(np.uint8)
    elif e == "fade":
        al = ease(u) * m[y1:y2, x1:x2, None]
        F[y1:y2, x1:x2] = (F[y1:y2, x1:x2] * (1 - al) + cur[y1:y2, x1:x2] * al).astype(np.uint8)
    elif e == "wheel":
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        yy, xx = np.mgrid[y1:y2, x1:x2]
        ang = (np.arctan2(xx - cx, -(yy - cy)) % (2 * np.pi)) / (2 * np.pi)
        al = (ang <= ease(u)).astype(np.float32)[..., None] * m[y1:y2, x1:x2, None]
        F[y1:y2, x1:x2] = (F[y1:y2, x1:x2] * (1 - al) + cur[y1:y2, x1:x2] * al).astype(np.uint8)
    elif e == "photo":
        paste_scaled(F, cur, m, bb, 1.12 - 0.12 * ease_out(u), min(1, u * 2.2))
    elif e == "pop":
        d1 = 0.35 / 0.65
        if u < d1: paste_scaled(F, cur, m, bb, zoom_curve(u / d1), min(1, u / d1 * 2.5))
        else:
            v = (u - d1) / (1 - d1); s = 1 + 0.08 * math.sin(math.pi * v)
            paste_scaled(F, cur, m, bb, s, 1.0)
    else:  # zoom
        paste_scaled(F, cur, m, bb, zoom_curve(u), min(1, u * 2.5))

def slide_frame(si, t):
    """第 si 页在时刻 t 的画面（过渡结束后的内容）"""
    sl = SL[si]; bl = sl["blocks"]
    done = [b for b in bl if t >= b["t"] + DUR.get(b["eff"], 0.35)]
    prog = [b for b in bl if b["t"] <= t < b["t"] + DUR.get(b["eff"], 0.35)]
    nd = 0
    for b in bl:                       # 已完成的连续前缀
        if b in done: nd = b["j"]
        else: break
    if not prog and all(b in done for b in bl[:nd]) and len(done) == nd:
        return sl["states"][nd]
    F = sl["states"][nd].copy()
    for b in bl[nd:]:
        if b in done: paste_scaled(F, sl["states"][b["j"]], b["mask"], b["bb"], 1.0, 1.0) if b["bb"] else None
        elif b in prog: apply_block(F, sl["states"][b["j"]], b, (t - b["t"]) / DUR.get(b["eff"], 0.35))
    return F

# ---------- 页面过渡 ----------
def persp_coeffs(dst_quad, w, h):
    """PIL PERSPECTIVE：把输出四边形 dst_quad 映射回源图 (0,0)(w,0)(w,h)(0,h)"""
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    A, B = [], []
    for (x, y), (X, Y) in zip(dst_quad, src):
        A.append([x, y, 1, 0, 0, 0, -X * x, -X * y]); B.append(X)
        A.append([0, 0, 0, x, y, 1, -Y * x, -Y * y]); B.append(Y)
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()

def cube_quad(which, th):
    """立方体绕竖轴向左转 th 弧度：which='A' 当前页（正面），'B' 新页（右侧面）的屏幕四边形"""
    half = WID / 2; d = 2.4 * WID; q = []
    for (x, y) in [(-half, -HEI / 2), (half, -HEI / 2), (half, HEI / 2), (-half, HEI / 2)]:
        if which == "A":
            xp = x * math.cos(th) - half * math.sin(th); zw = half - x * math.sin(th) - half * math.cos(th)
        else:
            xp = half * math.cos(th) + x * math.sin(th); zw = half - half * math.sin(th) + x * math.cos(th)
        f = d / (d + zw); q.append((WID / 2 + xp * f, HEI / 2 + y * f))
    return q

def warp(img, quad, shade):
    co = persp_coeffs(quad, WID, HEI)
    im = Image.fromarray(img).transform((WID, HEI), Image.PERSPECTIVE, co, Image.BILINEAR, fillcolor=(0, 0, 0))
    a = np.asarray(im, dtype=np.float32) * shade
    m = Image.new("L", (WID, HEI), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(m).polygon(quad, fill=255)
    return a, np.asarray(m, dtype=np.float32)[..., None] / 255

BG = np.full((HEI, WID, 3), 18, np.uint8)

def motion_blur_h(img, shift, n=None):
    """水平运动模糊：长度 |shift| 的连续盒式模糊（逐像素滑动平均，无分层）"""
    L = int(abs(shift))
    f = img.astype(np.float32)
    if L < 2: return f
    pad = np.pad(f, ((0, 0), (L // 2 + 1, L - L // 2), (0, 0)), mode="edge")
    c = np.cumsum(pad, axis=1)
    return (c[:, L:L + WID] - c[:, 0:WID]) / L

def _zoom(img, s):
    w, h = int(round(WID * s)), int(round(HEI * s)); x0, y0 = (w - WID) // 2, (h - HEI) // 2
    return Image.fromarray(img).resize((w, h), Image.BILINEAR).crop((x0, y0, x0 + WID, y0 + HEI))

def zoom_blur(img, s0, strength):
    """径向缩放模糊：先放大到 s0，再做三遍递进的缩放平均（8×8×8 份），模糊连续无分层"""
    cur = np.asarray(_zoom(img, s0) if abs(s0 - 1) > 1e-3 else Image.fromarray(img), np.float32)
    if strength < 0.004: return cur
    for st in (strength, strength / 8, strength / 64):
        acc = np.zeros_like(cur); u8 = np.clip(cur, 0, 255).astype(np.uint8)
        for i in range(8):
            acc += np.asarray(_zoom(u8, 1 + st * i / 7), np.float32)
        cur = acc / 8
    return cur

HDR, FTR = int(HEI * 0.085), int(HEI * 0.915)   # 标题条 / 页脚所在区域

def whip(A, B, u):
    """同章节：标题条和页脚原地叠化，中间内容区横向甩镜（带运动模糊）"""
    e = ease(u)
    F = (A.astype(np.float32) * (1 - e) + B.astype(np.float32) * e)        # 标题/页脚叠化
    mid = slice(HDR, FTR)
    sp = math.sin(math.pi * u)                                                # 速度：中间最快
    off = int(WID * e)
    blur = WID * 0.18 * sp
    strip = np.concatenate([A[mid], B[mid]], axis=1)                          # A|B 拼成一条横向长图
    view = strip[:, off:off + WID]
    F[mid] = motion_blur_h(view, -blur)
    return np.clip(F, 0, 255).astype(np.uint8)

def crosszoom(A, B, u):
    """跨章节：冲焦——A 向前冲入径向模糊，叠化成从模糊中收回的 B，中点带轻微闪白"""
    e = ease(u)
    if u < 0.5:
        v = u / 0.5; F = zoom_blur(A, 1 + 0.25 * v * v, 0.35 * v)
    else:
        v = (1 - u) / 0.5; F = zoom_blur(B, 1 + 0.25 * v * v, 0.35 * v)
    mix = np.clip((u - 0.4) / 0.2, 0, 1)
    if 0.4 < u < 0.6:   # 中间叠化，避免硬切
        FA = zoom_blur(A, 1.25, 0.35); FB = zoom_blur(B, 1.25, 0.35); F = FA * (1 - mix) + FB * mix
    flash = max(0, 1 - abs(u - 0.5) / 0.18) * 0.35
    F = F * (1 - flash) + 255 * flash
    return np.clip(F, 0, 255).astype(np.uint8)


def transition(name, A, B, u):
    u = min(1, max(0, u)); e = ease(u)
    if name == "Push":
        sh = int(WID * e); F = np.empty_like(A)
        F[:, :WID - sh] = A[:, sh:]; F[:, WID - sh:] = B[:, :sh]; return F
    if name == "Conveyor":   # 两页缩小、平移、再放大，像传送带
        s = 1 - 0.18 * math.sin(math.pi * u); F = BG.copy().astype(np.float32)
        for img, off in ((A, -e), (B, 1 - e)):
            w, h = int(WID * s), int(HEI * s)
            sm = np.asarray(Image.fromarray(img).resize((w, h), Image.BILINEAR))
            x0 = int(WID / 2 - w / 2 + off * (WID * 1.02)); y0 = int(HEI / 2 - h / 2)
            sx1 = max(0, -x0); dx1 = max(0, x0); ww = min(w - sx1, WID - dx1)
            if ww > 0: F[y0:y0 + h, dx1:dx1 + ww] = sm[:, sx1:sx1 + ww]
        return F.astype(np.uint8)
    if name == "ZoomIn":     # 新页从中心放大冲出
        s = 0.35 + 0.65 * ease_out(u); F = (A * (1 - 0.6 * e)).astype(np.uint8)
        paste_scaled(F, B, np.ones((HEI, WID), bool), (0, 0, WID, HEI), s, min(1, u * 1.6)); return F
    if name == "Vortex":     # 旋转放大进入
        F = (A * (1 - 0.7 * e)).astype(np.uint8)
        s = 0.25 + 0.75 * ease_out(u); ang = -120 * (1 - ease_out(u))
        im = Image.fromarray(B).resize((int(WID * s), int(HEI * s)), Image.BILINEAR).convert("RGBA").rotate(ang, expand=True, resample=Image.BILINEAR)
        a = np.asarray(im, np.float32); h, w = a.shape[:2]; x0, y0 = (WID - w) // 2, (HEI - h) // 2
        sx1, sy1 = max(0, -x0), max(0, -y0); dx1, dy1 = max(0, x0), max(0, y0)
        ww, hh = min(w - sx1, WID - dx1), min(h - sy1, HEI - dy1)
        a = a[sy1:sy1 + hh, sx1:sx1 + ww]; al = a[..., 3:4] / 255 * min(1, u * 1.8)
        reg = F[dy1:dy1 + hh, dx1:dx1 + ww].astype(np.float32)
        F[dy1:dy1 + hh, dx1:dx1 + ww] = (reg * (1 - al) + a[..., :3] * al).astype(np.uint8); return F
    if name == "Blinds":     # 竖条翻转
        n = 12; sw = WID // n; F = A.copy()
        for i in range(n):
            x1 = i * sw; x2 = WID if i == n - 1 else x1 + sw
            ui = min(1, max(0, (u - i * 0.03) / (1 - 0.33)))
            cw = int((x2 - x1) * ease(ui)); c = x1 + (x2 - x1) // 2
            F[:, c - cw // 2:c - cw // 2 + cw] = B[:, c - cw // 2:c - cw // 2 + cw]
        return F
    if name == "Cube":       # 立方体向左旋转
        ang = e * math.pi / 2; F = BG.astype(np.float32).copy()
        qa = cube_quad("A", ang); qb = cube_quad("B", ang)
        for img, q, sh in ((A, qa, 1 - 0.45 * e), (B, qb, 0.55 + 0.45 * e)):
            xs = [p[0] for p in q]
            if max(xs) - min(xs) < 4: continue
            a, m = warp(img, q, sh); F = F * (1 - m) + a * m
        return F.astype(np.uint8)
    if name == "Whip": return whip(A, B, u)
    if name == "CrossZoom": return crosszoom(A, B, u)
    if name == "Fade":
        return (A * (1 - e) + B * e).astype(np.uint8)
    return B

def last_frame(si):
    return SL[si]["states"][-1]

def frame_at(t):
    si = 0
    for i, sl in enumerate(SL):
        if t >= sl["S"]: si = i
    sl = SL[si]
    if si > 0 and t < sl["S"] + sl["D"]:
        return transition(sl["trans"], last_frame(si - 1), slide_frame(si, sl["S"] + sl["D"]), (t - sl["S"]) / sl["D"])
    return slide_frame(si, t)

TOTAL = AUDIO_END + 1.5
def final_frame(t):
    if t > AUDIO_END + 0.5:   # 结尾淡出到黑屏
        return transition("Fade", last_frame(len(SL) - 1), np.zeros((HEI, WID, 3), np.uint8), (t - AUDIO_END - 0.5) / 1.0)
    return frame_at(t)

if __name__ == "__main__":
    if sys.argv[1] == "--frames":
        os.makedirs(f"{W}/anim/preview", exist_ok=True)
        for ts in sys.argv[2:]:
            Image.fromarray(final_frame(float(ts))).save(f"{W}/anim/preview/f{float(ts):07.2f}.jpg", quality=88)
        sys.exit()
    if sys.argv[1] == "--clip":   # --clip 起 止 输出.mp4
        t0, t1, out = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WID}x{HEI}", "-r", str(FPS),
                               "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
        for i in range(int(t0 * FPS), int(t1 * FPS)): ff.stdin.write(final_frame(i / FPS).tobytes())
        ff.stdin.close(); ff.wait(); sys.exit()
    out = sys.argv[1]
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WID}x{HEI}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    n = int(TOTAL * FPS)
    for i in range(n):
        ff.stdin.write(final_frame(i / FPS).tobytes())
        if i % 900 == 0: print(f"{i / FPS:.0f}s", file=sys.stderr, flush=True)
    ff.stdin.close(); ff.wait()
    print("done", out)
