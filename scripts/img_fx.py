"""布局文件里用的图片处理：把用户原照片裁成目标比例、调成设计稿的色调、加渐隐透明边，输出 PNG 再交给 ("img", 路径, box, "stretch")。
结果缓存在 项目/out/_fx/，参数不变就不重算。
  photo(src, box, fade=None, grade=None, focus=(0.5, 0.5), radius=0)
    box：放置框（预览坐标），按它的宽高比裁切（focus 为保留中心，0~1）
    fade：[(边, 起点, 终点), ...]，边 = "top"/"bottom"/"left"/"right"；起点/终点为从该边量起的比例，
          例如 ("bottom", 0.0, 0.45) 表示下沿往上 45% 内由全透明渐变到不透明
    grade：(色调 "RRGGBB", 强度 0~1, 亮度系数)，例如 ("14233F", 0.35, 0.85) 把照片压暗并偏藏蓝
    radius：圆角半径（预览像素）"""
import os, hashlib, json
import numpy as np
from PIL import Image, ImageDraw
from common import W

def photo(src, box, fade=None, grade=None, focus=(0.5, 0.5), radius=0, scale=1.8):
    key = hashlib.md5(json.dumps([src, os.path.getmtime(src), box, fade, grade, focus, radius, scale]).encode()).hexdigest()[:16]
    os.makedirs(f"{W}/out/_fx", exist_ok=True); dst = f"{W}/out/_fx/{key}.png"
    if os.path.exists(dst): return dst
    im = Image.open(src).convert("RGB")
    bw, bh = box[2] - box[0], box[3] - box[1]; ar = bw / bh
    if im.width / im.height > ar:   # 太宽，裁左右
        w = int(im.height * ar); x = int((im.width - w) * focus[0]); im = im.crop((x, 0, x + w, im.height))
    else:
        h = int(im.width / ar); y = int((im.height - h) * focus[1]); im = im.crop((0, y, im.width, y + h))
    tw, th = int(bw * scale), int(bh * scale)
    if im.width > tw: im = im.resize((tw, th), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    if grade:
        c, s, br = grade; t = np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
        lum = a.mean(-1, keepdims=True)
        a = (a * (1 - s) + (lum / 255 * t * 1.6) * s) * br
    alpha = np.ones(a.shape[:2], np.float32)
    H, Wd = alpha.shape
    for side, s0, s1 in fade or []:
        n = H if side in ("top", "bottom") else Wd
        ramp = np.clip((np.arange(n) / n - s0) / max(1e-3, s1 - s0), 0, 1); ramp = ramp * ramp * (3 - 2 * ramp)  # 平滑
        if side in ("bottom", "right"): ramp = ramp[::-1]
        alpha *= ramp[:, None] if side in ("top", "bottom") else ramp[None, :]
    out = Image.fromarray(np.dstack([np.clip(a, 0, 255), alpha * 255]).astype(np.uint8), "RGBA")
    if radius:
        m = Image.new("L", out.size, 0); r = int(radius * out.width / bw)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, out.width - 1, out.height - 1), r, fill=255)
        out.putalpha(Image.fromarray((np.asarray(out.getchannel("A"), np.float32) * np.asarray(m) / 255).astype(np.uint8)))
    out.save(dst)
    return dst
