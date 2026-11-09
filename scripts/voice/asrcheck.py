"""识别几段音频的文字（简体），输出 JSON {文件: 文字}。在主环境（$PY，装 faster-whisper）里运行，patch.py 用它给候选打分。
用法：asrcheck.py [--model small] a.wav b.wav …
音频先用 ffmpeg 读成数组再交给 faster-whisper（部分 PyAV 版本直接传路径会报错）。"""
import sys, json, argparse, subprocess
import numpy as np
from faster_whisper import WhisperModel
import opencc

def load16k(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

ap = argparse.ArgumentParser(); ap.add_argument("--model", default="small"); ap.add_argument("files", nargs="+")
a = ap.parse_args()
cc = opencc.OpenCC("t2s"); m = WhisperModel(a.model, device="cpu", compute_type="int8")
out = {}
for f in a.files:
    segs, _ = m.transcribe(load16k(f), language="zh", vad_filter=True, condition_on_previous_text=False)
    out[f] = cc.convert("".join(s.text for s in segs)).strip()
print(json.dumps(out, ensure_ascii=False))
