"""B 段：色键对象板 → 透明 PNG 切片（思路参考 ppt-master slice_images.py，重写）。
对象板是一张与设计稿同尺寸的图：要的对象留在原位，其余全是纯键色（#00FF00 / #0000FF / #FF0000）。
抠图：像素 = α·前景 + (1-α)·键色，取能解释每个通道的最小 α（保留软阴影和抗锯齿），再反解前景色，顺带去掉溢色。
切片：按连通区域自动切（相距 gap 像素内的算一块），每块存一张 PNG，并记下在 1600×900 预览坐标里的框。
用法：key_slice.py 对象板.png 输出目录 [--key 00FF00] [--gap 18] [--min 300] [--boxes boxes.json]
  --boxes：{"名字": [x1,y1,x2,y2]}（预览坐标）时按给定框裁，否则自动切。输出 输出目录/pieces.json"""
import sys, os, json, argparse
import numpy as np
from PIL import Image

def unkey(rgb, key):
    c = rgb.astype(np.float32) / 255; k = np.array(key, np.float32) / 255
    # 键色每个通道非 0 即 1：通道为 0 时 α ≥ c，为 1 时 α ≥ 1 - c
    need = np.where(k > 0.5, 1 - c, c)
    a = need.max(-1)
    a = np.clip((a - 0.04) / 0.96, 0, 1)            # 压掉压缩噪声带来的淡雾
    # 离键色远的像素一律不透明：否则暗色、饱和色会被误判成半透明，反解时减掉键色而偏色（暗蓝发绿、金色发红）
    dist = np.abs(c - k).max(-1)
    a = np.where(dist > 0.6, 1.0, a)
    f = (c - (1 - a[..., None]) * k) / np.maximum(a[..., None], 1e-3)
    # 去溢色：半透明边缘上，键色通道不超过其余通道的平均值（绿键时消掉黄绿光边）；不透明像素不动
    other = np.where(k > 0.5, 0, f).sum(-1, keepdims=True) / max(1, int((k <= 0.5).sum()))
    edge = (a < 0.995)[..., None] & (k > 0.5)
    f = np.where(edge, np.minimum(f, other), f)
    out = np.dstack([np.clip(f, 0, 1) * 255, a * 255]).astype(np.uint8)
    return out

def components(alpha, gap, min_area):
    import cv2
    m = (alpha > 24).astype(np.uint8)
    m2 = cv2.dilate(m, np.ones((gap, gap), np.uint8)) if gap > 1 else m
    n, lab, st, _ = cv2.connectedComponentsWithStats(m2, 8)
    boxes = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        sub = m[y:y + h, x:x + w] & (lab[y:y + h, x:x + w] == i)
        if sub.sum() >= min_area: boxes.append((x, y, x + w, y + h))
    return sorted(boxes, key=lambda b: (b[1] // 40, b[0]))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plate"); ap.add_argument("out")
    ap.add_argument("--key", default="00FF00"); ap.add_argument("--gap", type=int, default=18)
    ap.add_argument("--min", type=int, default=300); ap.add_argument("--boxes")
    a = ap.parse_args()
    im = Image.open(a.plate).convert("RGB"); s = 1600 / im.width
    key = [int(a.key[i:i + 2], 16) for i in (0, 2, 4)]
    rgba = unkey(np.asarray(im), key)
    os.makedirs(a.out, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(os.path.join(a.out, "_plate_alpha.png"))
    if a.boxes:
        named = {n: [int(v / s) for v in b] for n, b in json.load(open(a.boxes)).items()}
    else:
        named = {f"obj{i + 1:02d}": b for i, b in enumerate(components(rgba[..., 3], a.gap, a.min))}
    pieces = {}
    for n, (x1, y1, x2, y2) in named.items():
        cut = Image.fromarray(rgba[y1:y2, x1:x2], "RGBA"); bb = cut.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
        if not bb: continue
        cut = cut.crop(bb); X1, Y1 = x1 + bb[0], y1 + bb[1]
        touch = bb[0] == 0 or bb[1] == 0 or bb[2] == x2 - x1 or bb[3] == y2 - y1
        cut.save(os.path.join(a.out, f"{n}.png"))
        pieces[n] = dict(file=f"{n}.png", box=[round(X1 * s, 1), round(Y1 * s, 1), round((X1 + cut.width) * s, 1), round((Y1 + cut.height) * s, 1)],
                         touches_edge=bool(touch and a.boxes))
    json.dump(pieces, open(os.path.join(a.out, "pieces.json"), "w"), ensure_ascii=False, indent=1)
    print(f"切出 {len(pieces)} 块 → {a.out}/pieces.json")
    for n, p in pieces.items(): print(f"  {n}: {[int(v) for v in p['box']]}" + ("  ⚠ 碰到框边，可能被截断" if p["touches_edge"] else ""))

if __name__ == "__main__":
    main()
