"""配音脚本共用的音频小工具（只依赖 numpy、soundfile、ffmpeg）"""
import subprocess
import numpy as np

def load_mono(path, sr, ss=None, to=None):
    """用 ffmpeg 读成单声道 float32，可截取 [ss, to] 秒"""
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(ss)] if ss is not None else []) + (["-to", str(to)] if to is not None else [])
    cmd += ["-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).astype(np.float64)

def envelope(x, sr, hop=0.005, win=0.02):
    h, w = int(sr * hop), int(sr * win); n = max(1, (len(x) - w) // h)
    return np.array([np.sqrt((x[i * h:i * h + w] ** 2).mean() + 1e-12) for i in range(n)]), h

def onoff(x, sr, rel=-35):
    """有声部分的起止秒（比峰值低 rel dB 以内算有声）"""
    e, h = envelope(x, sr); db = 20 * np.log10(e); idx = np.where(db > db.max() + rel)[0]
    return idx[0] * h / sr, (idx[-1] * h + int(sr * 0.02)) / sr

def active_rms(x, sr):
    """有声帧的均方根，用来对齐响度"""
    e, _ = envelope(x, sr); db = 20 * np.log10(e); return np.sqrt((e[db > db.max() - 25] ** 2).mean())

def trim(x, sr, pre=0.03, post=0.08):
    s, e = onoff(x, sr, -40)
    return x[max(0, int((s - pre) * sr)):int((e + post) * sr)]

def speech_span(x, sr, rel=-35, gap=0.06):
    """一句话的有声起止秒。窗口开头 / 结尾若正压在别的句子尾巴 / 开头上，先跳过到第一段 ≥gap 的静音再算"""
    e, h = envelope(x, sr); db = 20 * np.log10(e); loud = db > db.max() + rel
    n, g = len(loud), max(1, int(gap * sr / h))
    def quiet_run(start, step):
        i, run = start, 0
        while 0 <= i < n:
            run = run + 1 if not loud[i] else 0
            if run >= g: return i
            i += step
        return None
    a = 0
    if loud[:g].any():
        q = quiet_run(0, 1); a = q if q is not None and q < n // 2 else 0
    b = n - 1
    if loud[-g:].any():
        q = quiet_run(n - 1, -1); b = q if q is not None and q > n // 2 else n - 1
    idx = np.where(loud[a:b + 1])[0] + a
    return idx[0] * h / sr, (idx[-1] * h + int(sr * 0.02)) / sr
