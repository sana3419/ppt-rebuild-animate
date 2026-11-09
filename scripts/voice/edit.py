"""D 段配音 · 改稿：删几个字、整句换说法、插一句新话、页与页之间加停顿。和 patch.py 不同，这里**允许改变总时长**，
改完重跑 run.sh asr 重新对齐，后面的画面跟着走。
在配音环境（$VOICE_PY）里运行，项目目录下，先跑过 run.sh asr（要用 anim/asr.json 的逐字时间和 anim/lines_timed.json）：
  edit.py 改稿.json
改稿.json：{"edits": [
  {"op": "cut",     "line": "第一法规已经到位", "text": "法规已经到位", "pause": 0.3},   删掉一句里的几个字（按逐字时间切，pause = 切口补的停顿秒数，默认 0）
  {"op": "replace", "line": "原句", "text": "新句", "say": "读音版"},                    整句换成克隆出的新句（自然时长，不伸缩）；say 可选：
                                                                                       多音字念错时写同音字（如「栅格」写成「删格」），讲稿仍用 text
  {"op": "insert",  "before": "某句", "text": "新句", "pause": 0.3},                     在某句前插一句克隆的新话
  {"op": "gap",     "before": "某句", "min": 1.4}                                         保证某句前至少有 min 秒停顿（翻页留给画面先出）
 ], "seeds": [0, 1, 2], "speeds": [0.9, 1.0]}                                            每句克隆的候选数（种子 × 语速），句子多时可减少
"line"/"before" 写讲稿里那一句（或能唯一定位它的片段），也可以写句子序号（从 0 数）。
replace / insert 可加 "ref_lines": [a, b]：用第 a～b 句的原声做克隆参考（自动选的参考跨了停顿或翻页时，新句开头容易串进参考的尾音）。克隆参考默认取目标句附近 8～15 s 的原声。
输出 input/<原名>-改稿.wav、anim/voice/edit/报告.json；project.json 的 media 指向新文件（原值存到 media_original）。
记得同步改讲稿 input/讲稿.txt（报告里会列出新的句子），再 run.sh asr。"""
import sys, os, json, re, subprocess, argparse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import P, CFG
import numpy as np, soundfile as sf
from audio_util import load_mono, onoff, active_rms, envelope
import clonelib as C

norm = C.norm

def find_line(lines, key):
    if isinstance(key, int): return key            # 也可以直接写句子序号（从 0 数）
    hit = [k for k, l in enumerate(lines) if norm(key) in norm(l["text"])]
    if len(hit) != 1: raise SystemExit(f"讲稿里含「{key}」的句子有 {len(hit)} 句，请写得更具体")
    return hit[0]

def chars_of(asr, t0, t1):
    """[(字, 起, 止)]：逐字时间（落在 t0–t1 内的识别词按字均分）"""
    out = []
    for seg in asr:
        for w in seg["words"]:
            cs = [c for c in w["w"] if re.match(r"\w", c)]
            if not cs or w["e"] < t0 - 0.05 or w["s"] > t1 + 0.05: continue
            d = (w["e"] - w["s"]) / len(cs)
            out += [(c, w["s"] + i * d, w["s"] + (i + 1) * d) for i, c in enumerate(cs)]
    return out

def locate(lines, asr, i):
    """讲稿第 i 句在逐字时间上的位置：返回 (逐字列表, 本句第一个字的下标)。识别可能是繁体、窗口里也混着前后句的字，
    所以把讲稿这句按偏移量贴到识别字串上，取逐字相同最多的位置"""
    L = lines[i]; cs = chars_of(asr, L["start"] - 0.6, L["end"] + 0.9); s = "".join(c for c, _, _ in cs); lt = norm(L["text"])
    score = lambda o: sum(1 for q, c in enumerate(lt) if 0 <= o + q < len(s) and s[o + q] == c)
    off = max(range(-len(lt) + 1, len(s)), key=score)
    if score(off) < len(lt) * 0.4: raise SystemExit(f"在「{L['text']}」附近的识别结果里对不上位置")
    return cs, off

def quiet_point(m, sr, t, win=0.08):
    """t 附近 ±win 内能量最低的时刻（切口落在字与字之间的缝里）"""
    e, h = envelope(m[max(0, int((t - win) * sr)):int((t + win) * sr)], sr, hop=0.002, win=0.01)
    return t - win + int(np.argmin(e)) * h / sr if len(e) else t

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("spec")
    ap.add_argument("--asr-model", default=CFG.get("asr_model", "small"))
    a = ap.parse_args()
    spec = json.load(open(P(a.spec) if not os.path.isabs(a.spec) else a.spec, encoding="utf8"))
    lines = json.load(open(P("anim", "lines_timed.json"), encoding="utf8"))
    asr = json.load(open(P("anim", "asr.json"), encoding="utf8"))
    wd = P("anim", "voice", "edit"); os.makedirs(wd, exist_ok=True)
    media = P(CFG["media"]); orig_wav = os.path.join(wd, "orig.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", media, "-vn", "-c:a", "pcm_f32le", orig_wav], check=True)
    orig, sr = sf.read(orig_wav, dtype="float64", always_2d=True); om = orig.mean(1); ch = orig.shape[1]
    ops, report, new_script, pre = [], [], {}, {}      # ops: (起, 止, 插入的音频)，原音频 [起, 止) 换成插入的音频
    sil = lambda s: np.zeros((int(s * sr), ch))

    seeds, speeds = spec.get("seeds", [0, 1, 2]), spec.get("speeds", [0.9, 1.0])
    def clone(text, near, tag, say=None, ref_lines=None):
        """按逗号、句号拆成短分句逐句克隆再拼接：一口气克隆十几秒的长句容易漏字、串进参考里的话
        ref_lines=[a, b]：指定用讲稿第 a～b 句的原声做参考（自动选的参考里有停顿、翻页时，新句开头容易串进参考的尾巴）"""
        r0, r1, rtext = C.ref_from(lines, *ref_lines) if ref_lines else C.pick_ref(lines, near)
        ref = os.path.join(wd, f"{tag}_ref.wav"); C.write_ref(media, r0, r1, ref)
        L = lines[near]; seg = om[int(L["start"] * sr):int(L["end"] * sr)]; level = active_rms(seg, sr)
        parts, out = re.split(r"(?<=[，。；！？])", say or text), []
        parts = [x for x in parts if norm(x)]
        for n, part in enumerate(parts):
            cands = C.candidates(ref, rtext, part, wd, f"{tag}c{n}", seeds, speeds)
            best, sim, heard = C.best(cands, part, sr, None, a.asr_model)
            if sim < 0.9:   # 不够好再多生成两个种子挑一次
                more = C.candidates(ref, rtext, part, wd, f"{tag}c{n}", [max(seeds) + 1, max(seeds) + 2], speeds)
                best, sim, heard = C.best(cands + more, part, sr, None, a.asr_model)
            g = load_mono(best, sr); on, off = onoff(g, sr, -45); g = g[max(0, int((on - 0.03) * sr)):int((off + 0.12) * sr)]   # -45 dB：句尾轻声字（如「后」）不被切掉
            g *= level / max(1e-6, active_rms(g, sr))          # 响度对齐目标句附近的原声
            out += [g, np.zeros(int((0.28 if part.endswith(("。", "；")) else 0.16) * sr))]
            report.append(dict(text=part, chosen=os.path.basename(best), match=round(sim, 3), heard=heard))
        g = np.concatenate(out[:-1]) if out else np.zeros(0)
        return np.repeat(g[:, None], ch, 1)

    for k, e in enumerate(spec["edits"]):
        if e["op"] == "cut":
            i = find_line(lines, e["line"]); L = lines[i]
            jt = norm(L["text"]).find(norm(e["text"]))
            if jt < 0: raise SystemExit(f"「{L['text']}」里没有「{e['text']}」")
            cs, off = locate(lines, asr, i); j = off + jt
            n = len(norm(e["text"])); t0 = quiet_point(om, sr, cs[j][1]); t1 = quiet_point(om, sr, cs[j + n - 1][2])
            ops.append((t0, t1, sil(e.get("pause", 0.0))))
            new_script[i] = L["text"].replace(e["text"], "")
        elif e["op"] == "replace":
            i = find_line(lines, e["line"]); L = lines[i]
            cs, off = locate(lines, asr, i); n = len(norm(L["text"]))
            last = cs[min(len(cs) - 1, off + n - 1)]                       # 对齐表里的 end 是最后一个字的起点，要用它的终点
            t0 = quiet_point(om, sr, L["start"]); t1 = quiet_point(om, sr, last[2])
            ops.append((t0, t1, clone(e["text"], i, f"r{k}", e.get("say"), e.get("ref_lines")))); new_script[i] = e["text"]
        elif e["op"] == "insert":
            i = find_line(lines, e["before"]); t = quiet_point(om, sr, lines[i]["start"])
            ops.append((t, t, np.vstack([clone(e["text"], i, f"i{k}", e.get("say"), e.get("ref_lines")), sil(e.get("pause", 0.3))])))
            pre.setdefault(i, []).append(e["text"])          # 同一处插多句时按写的顺序排
        elif e["op"] == "gap":
            i = find_line(lines, e["before"])
            if i == 0: continue
            prev_end, t = lines[i - 1]["end"], lines[i]["start"]
            if t - prev_end < e["min"]:
                t = quiet_point(om, sr, (prev_end + t) / 2, 0.05); ops.append((t, t, sil(e["min"] - (lines[i]["start"] - prev_end))))
        else:
            raise SystemExit(f"不认识的操作 {e['op']}")
    ops.sort(key=lambda o: (o[0], o[1]))
    for (a0, a1, _), (b0, _, _) in zip(ops, ops[1:]):
        if b0 < a1 - 1e-6: raise SystemExit(f"两处修改重叠：{a0:.2f}-{a1:.2f} 与 {b0:.2f}")
    # 按顺序拼：原声片段 + 插入内容；接缝 8 ms 交叉淡入淡出，避免咔哒声
    parts, cur, fade = [], 0, int(0.008 * sr)
    def piece(x):
        x = x.copy()
        if len(x) > 2 * fade: x[:fade] *= np.linspace(0, 1, fade)[:, None]; x[-fade:] *= np.linspace(1, 0, fade)[:, None]
        return x
    for t0, t1, ins in ops:
        parts += [piece(orig[cur:int(t0 * sr)]), ins]; cur = int(t1 * sr)
    parts.append(piece(orig[cur:]))
    out = np.vstack(parts)
    stem = os.path.splitext(os.path.basename(CFG.get("media_original", CFG["media"])))[0]
    rel = f"input/{stem}-改稿.wav"; sf.write(P(rel), out, sr, subtype="PCM_16")
    # 新讲稿：插入的句子放在目标句前；长句按标点拆成字幕行；整句删掉的行不留空行
    split = lambda t: [x for x in re.split(r"[，。；！？]", t) if x.strip()]
    script = []
    for i, l in enumerate(lines):
        for t in pre.get(i, []): script += split(t)
        script += split(new_script.get(i, l["text"]))
    open(os.path.join(wd, "新讲稿.txt"), "w", encoding="utf8").write("\n".join(script) + "\n")
    json.dump(dict(clones=report, length=[round(len(orig) / sr, 2), round(len(out) / sr, 2)]),
              open(os.path.join(wd, "报告.json"), "w"), ensure_ascii=False, indent=1)
    cfg = json.load(open(P("project.json"), encoding="utf8"))
    if cfg["media"] != rel: cfg.setdefault("media_original", cfg["media"]); cfg["media"] = rel
    json.dump(cfg, open(P("project.json"), "w"), ensure_ascii=False, indent=1)
    print(f"改稿 → {rel}（{len(orig) / sr:.1f} s → {len(out) / sr:.1f} s）；新讲稿草稿 anim/voice/edit/新讲稿.txt（核对后替换 input/讲稿.txt 再 run.sh asr）")

if __name__ == "__main__":
    main()
