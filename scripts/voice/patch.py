"""D 段配音 · 局部改句：录音里某一句说错了，用说话人自己的声音克隆出新句，等长替换进原录音，其余时间一秒不动。
在配音环境（$VOICE_PY）里运行，项目目录下，先跑过 run.sh asr（要用 anim/lines_timed.json 定位句子）：
  patch.py --old "分五个部分" --new "下面分四个部分汇报。" [--seeds 0,1,2] [--speeds 0.9,1.0] [--ref 43.6-54.7 --ref-text "…"]
做法：
  1. 在 lines_timed.json 里找含 --old 的那句，定出替换区间（前后各延到与相邻句的中点）。
  2. 参考片段：默认取目标句之前（不够再往后）相邻的几句，凑够 8～15 s，文字用讲稿原文；也可用 --ref 指定。
  3. 每个种子 × 语速各生成一版，调主环境的识别（$PY voice/asrcheck.py）给每版打分：文字吻合度优先，其次时长接近原句。
  4. 选中的一版去掉首尾静音 → rubberband 伸缩到原句有声时长（音高不变）→ 有声帧响度对齐 → 起点前 30 ms 交叉淡化、
     句尾淡出落在原句后的静音里。
输出 input/<原名>-改句.wav（多次改句会在上一次结果上继续改）、anim/voice/patch/报告.json；project.json 的 media 指向新文件。
替换完重跑 run.sh asr，时间轴不会变（等长替换）。"""
import sys, os, json, re, subprocess, difflib, argparse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import P, CFG
import numpy as np, soundfile as sf
from audio_util import load_mono, onoff, active_rms, speech_span

HERE = os.path.dirname(os.path.abspath(__file__))
norm = lambda t: re.sub(r"[^\w]", "", t)

def pick_ref(lines, i, lo=8.0, hi=15.0):
    """与第 i 句相邻、总长 lo～hi 秒的一段连续句子（不含第 i 句）"""
    best = None
    for a in range(len(lines)):
        for b in range(a, len(lines)):
            if a <= i <= b: break
            span = lines[b]["end"] - lines[a]["start"]
            if span > hi: break
            if span >= lo:
                d = min(abs(i - a), abs(i - b))
                if best is None or d < best[0]: best = (d, a, b)
    if not best: raise SystemExit("找不到 8～15 s 的参考片段，请用 --ref 起-止 --ref-text 指定")
    _, a, b = best
    return lines[a]["start"] - 0.1, lines[b]["end"] + 0.15, "".join(l["text"] for l in lines[a:b + 1])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True); ap.add_argument("--new", required=True)
    ap.add_argument("--seeds", default="0,1,2"); ap.add_argument("--speeds", default="0.9,1.0")
    ap.add_argument("--ref"); ap.add_argument("--ref-text"); ap.add_argument("--asr-model", default=CFG.get("asr_model", "small"))
    a = ap.parse_args()
    lines = json.load(open(P("anim", "lines_timed.json"), encoding="utf8"))
    hit = [k for k, l in enumerate(lines) if norm(a.old) in norm(l["text"])]
    if len(hit) != 1: raise SystemExit(f"讲稿里含「{a.old}」的句子有 {len(hit)} 句，请写得更具体")
    i = hit[0]; L = lines[i]
    c0 = (lines[i - 1]["end"] + L["start"]) / 2 if i else max(0, L["start"] - 0.3)
    c1 = (L["end"] + lines[i + 1]["start"]) / 2 if i + 1 < len(lines) else L["end"] + 0.4
    wd = P("anim", "voice", "patch"); os.makedirs(wd, exist_ok=True)
    media = P(CFG["media"])
    # 原录音（保留声道和采样率）
    orig_wav = os.path.join(wd, "orig.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", media, "-vn", "-c:a", "pcm_f32le", orig_wav], check=True)
    orig, sr = sf.read(orig_wav, dtype="float64", always_2d=True); om = orig.mean(1)
    # 参考片段
    if a.ref:
        if not a.ref_text: raise SystemExit("--ref 要配 --ref-text（参考片段的逐字文本）")
        r0, r1 = map(float, a.ref.split("-")); rtext = a.ref_text
    else:
        r0, r1, rtext = pick_ref(lines, i)
    ref = os.path.join(wd, "ref.wav"); sf.write(ref, load_mono(media, 24000, r0, r1), 24000)
    print(f"目标句 {L['start']:.2f}-{L['end']:.2f}「{L['text']}」；参考 {r0:.1f}-{r1:.1f} s「{rtext}」", flush=True)
    # 生成候选
    import torch, torchaudio
    torch.set_num_threads(os.cpu_count())
    torchaudio.load = lambda p, *x, **k: (lambda d: (torch.from_numpy(d[0].T.copy()), d[1]))(sf.read(p, dtype="float32", always_2d=True))
    from f5_tts.api import F5TTS
    f5 = None
    cands = []; refsig = [round(r0, 2), round(r1, 2), rtext, a.new]
    for seed in map(int, a.seeds.split(",")):
        for sp in map(float, a.speeds.split(",")):
            f = os.path.join(wd, f"cand_s{seed}_v{sp}.wav"); meta = f + ".json"
            if os.path.exists(f) and os.path.exists(meta) and json.load(open(meta)) == refsig:
                cands.append(f); continue                                   # 同参考、同新句的候选直接复用
            if f5 is None: f5 = F5TTS(model="F5TTS_v1_Base", device="cuda" if torch.cuda.is_available() else "cpu")
            f5.infer(ref, rtext, a.new, file_wave=f, seed=seed, speed=sp, nfe_step=32, remove_silence=False)
            json.dump(refsig, open(meta, "w")); cands.append(f); print("生成", os.path.basename(f), flush=True)
    # 打分：识别文字吻合度 + 时长接近
    py = os.environ.get("PY", "python3")
    r = subprocess.run([py, os.path.join(HERE, "asrcheck.py"), "--model", a.asr_model, *cands], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"识别候选失败（主环境 $PY）：\n{r.stderr[-1500:]}")
    asr = json.loads(r.stdout)
    w0, w1 = max(c0, L["start"] - 0.25), min(c1, L["end"] + 0.35)      # 只在这句自己的起止附近找有声部分，不把句后停顿和杂音算进去
    seg = om[int(w0 * sr):int(w1 * sr)]; o_on, o_off = speech_span(seg, sr); o_on += w0; o_off += w0; o_dur = o_off - o_on
    scored = []
    for f in cands:
        g = load_mono(f, sr); g_on, g_off = onoff(g, sr)
        sim = difflib.SequenceMatcher(None, norm(asr[f]), norm(a.new)).ratio()
        scored.append((sim, -abs(np.log((g_off - g_on) / o_dur)), f, asr[f]))
    scored.sort(reverse=True); sim, _, best, heard = scored[0]
    for s in scored: print(f"  {os.path.basename(s[2])}  吻合 {s[0]:.2f}  听成「{s[3]}」")
    if sim < 0.9: print(f"⚠ 最好的一版吻合度只有 {sim:.2f}，建议换参考片段或多给几个种子")
    # 伸缩到原句有声时长、对齐响度、交叉淡化
    g = load_mono(best, sr); g_on, g_off = onoff(g, sr); tempo = (g_off - g_on) / o_dur
    cut = os.path.join(wd, "cut.wav"); st_wav = os.path.join(wd, "stretched.wav")
    sf.write(cut, g[max(0, int((g_on - 0.04) * sr)):int((g_off + 0.06) * sr)], sr, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", cut, "-af",
                    f"rubberband=tempo={tempo:.6f}:pitchq=quality:formant=preserved:transients=mixed:detector=compound",
                    "-c:a", "pcm_f32le", st_wav], check=True)
    st, _ = sf.read(st_wav, dtype="float64"); st = st if st.ndim == 1 else st.mean(1)
    s_on, s_off = onoff(st, sr); st *= active_rms(om[int(o_on * sr):int(o_off * sr)], sr) / active_rms(st[int(s_on * sr):int(s_off * sr)], sr)
    r0i, r1i = int(c0 * sr), int(c1 * sr); room = om[r0i:r1i].copy(); new = np.zeros_like(room)
    pos = int(round((o_on - s_on) * sr)) - r0i                       # 新句有声起点对齐原句有声起点
    x0, x1 = max(0, pos), min(len(new), pos + len(st)); new[x0:x1] = st[x0 - pos:x1 - pos]
    xf = int(0.03 * sr); cf = max(0, int(o_on * sr) - r0i - int(0.035 * sr))
    fade = np.ones_like(room); fade[:cf] = 0; fade[cf:cf + xf] = np.linspace(0, 1, xf)
    tail = int(0.035 * sr); fade[-tail:] *= np.linspace(1, 0, tail)
    reg = room * (1 - fade) + new * fade
    out = orig.copy(); out[r0i:r1i] = reg[:, None]
    stem = os.path.splitext(os.path.basename(CFG.get("media_original", CFG["media"])))[0]
    rel = f"input/{stem}-改句.wav"; sf.write(P(rel), out, sr, subtype="PCM_16")
    rep = dict(line=L["text"], new=a.new, region=[round(c0, 3), round(c1, 3)], chosen=os.path.basename(best), heard=heard,
               match=round(sim, 3), tempo=round(tempo, 3), overflow=bool(pos + len(st) > len(new)))
    json.dump(rep, open(os.path.join(wd, "报告.json"), "w"), ensure_ascii=False, indent=1)
    if not 0.8 <= tempo <= 1.25: print(f"⚠ 伸缩比 {tempo:.2f} 偏大，新句和原句字数差太多时听感会变快/变慢")
    cfg = json.load(open(P("project.json"), encoding="utf8"))
    if cfg["media"] != rel: cfg.setdefault("media_original", cfg["media"]); cfg["media"] = rel
    json.dump(cfg, open(P("project.json"), "w"), ensure_ascii=False, indent=1)
    print(f"改句 → {rel}（选 {os.path.basename(best)}，吻合 {sim:.2f}，伸缩 {tempo:.2f}）；project.json 的 media 已指向它")

if __name__ == "__main__":
    main()
