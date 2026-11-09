"""D 段配音 · 整份克隆：讲稿 + 一段参考录音 → 逐句合成整份配音，句间按标点停顿。
在配音环境（$VOICE_PY，装 f5-tts）里运行，项目目录下：
  clone.py --ref 参考.wav --ref-text "参考录音逐字文本" [--speed 1.0] [--seed 0] [--only 1-5] [--out input/配音.wav]
参考录音：同一个人、8～15 s、语调平稳、无背景音；--ref-text 必须与录音逐字一致（标点照常写）。
输出：
  anim/voice/NNN.wav       每句一条（文本、参考、语速、种子不变就复用，改了哪句只重合成哪句）
  input/配音.wav           整份配音（--only 试听时只拼选中的句子，写到 anim/voice/试听.wav）
  anim/lines_timed.json    每句起止时间（合成时已知，不用再跑 run.sh asr）
  project.json 的 media 改成整份配音（原值存到 media_original）"""
import sys, os, json, hashlib, argparse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import P, W, CFG
import numpy as np, soundfile as sf
from audio_util import trim, load_mono

SR = 24000
PAUSE = {"。": 0.45, "！": 0.45, "？": 0.45, "…": 0.45, "；": 0.35, "：": 0.35, "，": 0.25, "、": 0.2}
PAGE_GAP = 0.6       # 换页（讲稿里的 # 标记）额外停顿
LEAD, TAIL = 0.5, 1.0

def script_lines():
    """[(页标记或 None, 句子)]；# 开头的行是页标记"""
    out, page = [], None
    for l in open(P(CFG["script"]), encoding="utf8"):
        l = l.strip()
        if not l: continue
        if l.startswith("#"): page = l.lstrip("#").strip(); continue
        out.append((page, l))
    return out

def patch_torchaudio():
    """部分环境 torchcodec 加载失败：让 torchaudio.load 走 soundfile"""
    import torch, torchaudio
    def _load(path, *a, **k):
        d, sr = sf.read(path, dtype="float32", always_2d=True)
        return torch.from_numpy(d.T.copy()), sr
    torchaudio.load = _load

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True); ap.add_argument("--ref-text", required=True)
    ap.add_argument("--speed", type=float, default=1.0); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--only", help="只合成第 a-b 句（从 1 数）试听"); ap.add_argument("--out", default="input/配音.wav")
    ap.add_argument("--threads", type=int, default=os.cpu_count())
    a = ap.parse_args()
    lines = script_lines()
    sel = range(len(lines))
    if a.only:
        x, y = (int(v) for v in a.only.split("-")); sel = range(x - 1, min(y, len(lines)))
    vd = P("anim", "voice"); os.makedirs(vd, exist_ok=True)
    idx_path = os.path.join(vd, "index.json"); idx = json.load(open(idx_path)) if os.path.exists(idx_path) else {}
    ref = os.path.abspath(a.ref); refsig = hashlib.md5(open(ref, "rb").read()).hexdigest()[:8]
    f5 = None
    for i in sel:
        key = hashlib.md5(json.dumps([lines[i][1], refsig, a.ref_text, a.speed, a.seed]).encode()).hexdigest()[:12]
        wav = os.path.join(vd, f"{i + 1:03d}.wav")
        if idx.get(str(i + 1)) == key and os.path.exists(wav): continue
        if f5 is None:
            import torch; torch.set_num_threads(a.threads); patch_torchaudio()
            from f5_tts.api import F5TTS
            f5 = F5TTS(model="F5TTS_v1_Base", device="cuda" if torch.cuda.is_available() else "cpu")
        f5.infer(ref, a.ref_text, lines[i][1], file_wave=wav, seed=a.seed, speed=a.speed, nfe_step=32, remove_silence=False)
        idx[str(i + 1)] = key; json.dump(idx, open(idx_path, "w"))
        print(f"{i + 1:3d}/{len(lines)} {lines[i][1]}", flush=True)
    # 拼接：每句去掉首尾静音，按句末标点停顿，换页多停一点
    parts, timed, t = [np.zeros(int(LEAD * SR))], [], LEAD
    for k, i in enumerate(sel):
        y = trim(load_mono(os.path.join(vd, f"{i + 1:03d}.wav"), SR), SR)
        timed.append({"text": lines[i][1], "start": round(t, 2), "end": round(t + len(y) / SR, 2)})
        parts.append(y); t += len(y) / SR
        if k + 1 < len(sel):
            gap = PAUSE.get(lines[i][1][-1], 0.3) + (PAGE_GAP if lines[sel[k + 1]][0] != lines[i][0] else 0)
            parts.append(np.zeros(int(gap * SR))); t += gap
    parts.append(np.zeros(int(TAIL * SR)))
    y = np.concatenate(parts); y *= 0.9 / max(1e-6, np.abs(y).max())
    if a.only:
        out = os.path.join(vd, "试听.wav"); sf.write(out, y, SR); print(f"试听 → {out}（{len(y) / SR:.1f} s）"); return
    out = P(a.out); os.makedirs(os.path.dirname(out), exist_ok=True); sf.write(out, y, SR)
    json.dump(timed, open(P("anim", "lines_timed.json"), "w"), ensure_ascii=False, indent=1)
    cfg = json.load(open(P("project.json"), encoding="utf8"))
    if cfg.get("media") != a.out:
        if cfg.get("media"): cfg.setdefault("media_original", cfg["media"])
        cfg["media"] = a.out; json.dump(cfg, open(P("project.json"), "w"), ensure_ascii=False, indent=1)
    print(f"整份配音 → {a.out}（{len(y) / SR:.1f} s，{len(timed)} 句）；已写 anim/lines_timed.json，project.json 的 media 已指向它")

if __name__ == "__main__":
    main()
