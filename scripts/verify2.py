"""成片自检（按块独有像素）：每块独有像素在视频中达到该块显示状态的时刻 vs 讲稿开讲时刻"""
import sys, os, json, subprocess, numpy as np
from PIL import Image
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
mp4 = sys.argv[1]; FPS = 10; w, h = 480, 270
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vf", f"fps={FPS},scale={w}:{h}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
V = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.int16)
TL = json.load(open(f"{W}/anim/timeline.json"))
ld = lambda p: np.asarray(Image.open(p).convert("RGB").resize((w, h), Image.BILINEAR), np.int16)
rows = []
for k, sl in enumerate(TL):
    pos = sl["pos"]; n = len(sl["blocks"])
    st = [ld(f"{W}/anim/states/p{pos:02d}_{j:02d}.png") for j in range(n + 1)]
    end = TL[k + 1]["S"] if k + 1 < len(TL) else json.load(open(f"{W}/anim/meta.json"))["audio_end"]
    for j, b in enumerate(sl["blocks"], 1):
        m = np.abs(st[j] - st[j - 1]).max(axis=2) > 30
        if m.sum() < 15: rows.append((pos, b["name"], b["t"] + 0.2, None, None)); continue
        i0 = int((sl["S"]) * FPS); i1 = min(len(V) - 1, int(end * FPS))
        t_app = None
        for i in range(i0, i1):
            if np.abs(V[i][m] - st[j][m]).mean() < 14: t_app = i / FPS; break
        cue = b["t"] + 0.2
        rows.append((pos, b["name"], round(cue, 2), t_app, round(t_app - cue, 2) if t_app is not None else None))
ok = [r for r in rows if r[4] is not None]; d = np.array([r[4] for r in ok])
print(f"块数 {len(rows)}  可测 {len(ok)}  偏差中位 {np.median(d):+.2f}s  |偏差|≤0.5s {np.mean(np.abs(d) <= 0.5) * 100:.0f}%  ≤1s {np.mean(np.abs(d) <= 1) * 100:.0f}%")
for r in rows:
    if r[4] is None or r[4] > 0.6 or r[4] < -1.0: print("  第%s页 %s 讲到%s 出现%s 偏差%s" % r)
json.dump(rows, open(f"{W}/anim/verify.json", "w"), ensure_ascii=False, indent=1)
