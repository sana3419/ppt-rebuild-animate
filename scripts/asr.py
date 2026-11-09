"""语音识别（逐字时间戳）：项目媒体 → anim/audio16k.wav → anim/asr.json。模型缓存见 env.sh 的 HF_HOME。
注意：不要加 initial_prompt（会让开头识别成乱码）。"""
import sys, os, json, subprocess, wave
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
import numpy as np
from faster_whisper import WhisperModel
os.makedirs(P("anim"), exist_ok=True)
wav = P("anim", "audio16k.wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", P(CFG["media"]), "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
with wave.open(wav) as wf:
    audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
m = WhisperModel(CFG.get("asr_model", "small"), device="cpu", compute_type="int8")
segs, info = m.transcribe(audio, language="zh", word_timestamps=True, vad_filter=True)
out = []
for s in segs:
    out.append({"start": s.start, "end": s.end, "text": s.text,
                "words": [{"s": w.start, "e": w.end, "w": w.word} for w in (s.words or [])]})
    print(f"{s.start:7.2f}-{s.end:7.2f} {s.text}", flush=True)
json.dump(out, open(P("anim", "asr.json"), "w"), ensure_ascii=False, indent=1)
