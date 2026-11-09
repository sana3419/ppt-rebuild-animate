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
import sys, os, json, re, subprocess, argparse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import P, CFG
import numpy as np, soundfile as sf
from audio_util import load_mono, onoff, active_rms, speech_span
import clonelib as C
from clonelib import pick_ref

norm = lambda t: re.sub(r"[^\w]", "", t)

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
    ref = os.path.join(wd, "ref.wav"); C.write_ref(media, r0, r1, ref)
    print(f"目标句 {L['start']:.2f}-{L['end']:.2f}「{L['text']}」；参考 {r0:.1f}-{r1:.1f} s「{rtext}」", flush=True)
    # 生成候选，按识别吻合度和时长挑一版
    w0, w1 = max(c0, L["start"] - 0.25), min(c1, L["end"] + 0.35)      # 只在这句自己的起止附近找有声部分，不把句后停顿和杂音算进去
    seg = om[int(w0 * sr):int(w1 * sr)]; o_on, o_off = speech_span(seg, sr); o_on += w0; o_off += w0; o_dur = o_off - o_on
    cands = C.candidates(ref, rtext, a.new, wd, "cand", [int(x) for x in a.seeds.split(",")], [float(x) for x in a.speeds.split(",")])
    best, sim, heard = C.best(cands, a.new, sr, o_dur, a.asr_model)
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
