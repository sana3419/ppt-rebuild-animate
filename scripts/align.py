"""文稿逐句对齐到语音时间轴，再与画面出现时间对比"""
import sys, os, json, re, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG, P
from opencc import OpenCC
T2S = OpenCC('t2s').convert
asr = json.load(open(P('anim', 'asr.json')))
words = [(w['s'], w['e'], w['w'].strip()) for s in asr for w in s['words'] if w['w'].strip()]
# 识别出的字序列，每个字带时间
chars = []
for s, e, w in words:
    w = re.sub(r'[^\w]', '', T2S(w))
    for j, c in enumerate(w):
        chars.append((c, s + (e - s) * j / max(1, len(w))))
asr_str = ''.join(c for c, _ in chars)
lines = [l.strip() for l in open(P(CFG['script']), encoding='utf8') if l.strip() and not l.lstrip().startswith('#')]   # # 开头是页标记
norm = lambda t: re.sub(r'[^\w]', '', t).replace('，', '')
# 用 difflib 把文稿全文与识别全文对齐，得到文稿每个字的时间
script = ''.join(norm(l) for l in lines)
sm = difflib.SequenceMatcher(None, script, asr_str, autojunk=False)
tmap = [None] * len(script)
for a, b, n in sm.get_matching_blocks():
    for k in range(n): tmap[a + k] = chars[b + k][1]
# 插值补齐没匹配上的字
known = [i for i, t in enumerate(tmap) if t is not None]
for i in range(len(tmap)):
    if tmap[i] is None:
        lo = max([k for k in known if k < i], default=None); hi = min([k for k in known if k > i], default=None)
        if lo is None: tmap[i] = tmap[hi]
        elif hi is None: tmap[i] = tmap[lo]
        else: tmap[i] = tmap[lo] + (tmap[hi] - tmap[lo]) * (i - lo) / (hi - lo)
res = []; p = 0
for l in lines:
    n = len(norm(l))
    if n == 0: continue
    res.append({'text': l, 'start': round(tmap[p], 2), 'end': round(tmap[p + n - 1], 2)}); p += n
json.dump(res, open(P('anim', 'lines_timed.json'), 'w'), ensure_ascii=False, indent=1)
print('对齐字符', sum(n for _, _, n in sm.get_matching_blocks()), '/', len(script))
for r in res[:15]: print(f"{r['start']:7.2f} {r['text']}")
