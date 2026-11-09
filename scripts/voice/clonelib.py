"""patch.py / edit.py 共用：选参考片段、克隆多个候选、用识别打分挑最好的一版"""
import os, json, re, subprocess, difflib
import numpy as np, soundfile as sf
from audio_util import load_mono, onoff

HERE = os.path.dirname(os.path.abspath(__file__))
norm = lambda t: re.sub(r"[^\w]", "", t)
_f5 = None

def pick_ref(lines, i, lo=8.0, hi=15.0):
    """与第 i 句相邻、总长 lo～hi 秒的一段连续句子（不含第 i 句），返回 (起, 止, 文字)"""
    best = None
    for a in range(len(lines)):
        for b in range(a, len(lines)):
            if a <= i <= b: break
            span = lines[b]["end"] - lines[a]["start"]
            if span > hi: break
            if span >= lo:
                d = min(abs(i - a), abs(i - b))
                if best is None or d < best[0]: best = (d, a, b)
    if not best: raise SystemExit("找不到 8～15 s 的参考片段，请手动指定参考")
    _, a, b = best
    return ref_from(lines, a, b)

def ref_from(lines, a, b):
    """讲稿第 a～b 句的原声做参考：返回 (起, 止, 文字)"""
    # 句与句之间补逗号、句末补句号：参考文字不带标点时，模型会把参考的尾巴接着念进新句开头
    text = "，".join(re.sub(r"[，。！？；、,.!?;]+$", "", l["text"]) for l in lines[a:b + 1]) + "。"
    # 对齐表里的 end 是最后一个字的「起点」：参考音频要往后多截到这个字念完（但不进下一句），
    # 否则参考文字比参考音频多出最后几个字，模型会把它们念进新句开头
    r1 = lines[b]["end"] + 0.6
    if b + 1 < len(lines): r1 = min(r1, lines[b + 1]["start"] - 0.05)
    return lines[a]["start"] - 0.1, r1, text

def write_ref(media, r0, r1, path):
    """截参考片段，前后补 0.3 s 静音（参考末尾没有停顿时，新句开头容易带出参考的尾音）"""
    y = load_mono(media, 24000, r0, r1); z = np.zeros(int(0.3 * 24000))
    sf.write(path, np.concatenate([z, y, z]), 24000)

def f5():
    global _f5
    if _f5 is None:
        import torch, torchaudio
        torch.set_num_threads(os.cpu_count())
        torchaudio.load = lambda p, *x, **k: (lambda d: (torch.from_numpy(d[0].T.copy()), d[1]))(sf.read(p, dtype="float32", always_2d=True))
        from f5_tts.api import F5TTS
        _f5 = F5TTS(model="F5TTS_v1_Base", device="cuda" if torch.cuda.is_available() else "cpu")
    return _f5

def candidates(ref, rtext, text, wd, tag, seeds=(0, 1, 2), speeds=(0.9, 1.0)):
    """每个种子 × 语速生成一版；同参考、同文字的候选直接复用"""
    os.makedirs(wd, exist_ok=True); out = []; sig = [os.path.getsize(ref), rtext, text]
    for seed in seeds:
        for sp in speeds:
            f = os.path.join(wd, f"{tag}_s{seed}_v{sp}.wav"); meta = f + ".json"
            if not (os.path.exists(f) and os.path.exists(meta) and json.load(open(meta)) == sig):
                f5().infer(ref, rtext, text, file_wave=f, seed=seed, speed=sp, nfe_step=32, remove_silence=False)
                json.dump(sig, open(meta, "w")); print("生成", os.path.basename(f), flush=True)
            out.append(f)
    return out

def heard(files, model="small"):
    """调主环境（$PY，装 faster-whisper）识别每个文件"""
    r = subprocess.run([os.environ.get("PY", "python3"), os.path.join(HERE, "asrcheck.py"), "--model", model, *files], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"识别候选失败（主环境 $PY）：\n{r.stderr[-1500:]}")
    return json.loads(r.stdout)

def best(files, text, sr, target_dur=None, model="small"):
    """文字吻合度优先，其次（给了 target_dur 时）有声时长接近；返回 (文件, 吻合度, 听成)，并打印每版结果"""
    asr = heard(files, model); scored = []
    for f in files:
        sim = difflib.SequenceMatcher(None, norm(asr[f]), norm(text)).ratio()
        if norm(text) and not norm(asr[f]).endswith(norm(text)[-1]): sim -= 0.1   # 句尾字丢了比同音错字严重（识别常把同音字认错）
        if norm(text) and not norm(asr[f]).startswith(norm(text)[0]): sim -= 0.1  # 开头多出参考的尾音同样不能要
        g = load_mono(f, sr); on, off = onoff(g, sr)
        closeness = -abs(np.log((off - on) / target_dur)) if target_dur else 0
        scored.append((sim, closeness, f, asr[f]))
    scored.sort(reverse=True)
    for s in scored: print(f"  {os.path.basename(s[2])}  吻合 {s[0]:.2f}  听成「{s[3]}」")
    sim, _, f, h = scored[0]
    if sim < 0.9: print(f"⚠ 「{text}」最好的一版吻合度只有 {sim:.2f}，建议换参考片段或多给几个种子")
    return f, sim, h
