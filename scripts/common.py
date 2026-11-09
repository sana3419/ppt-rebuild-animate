"""公共：定位项目目录、读项目配置。所有脚本都在「项目目录」上工作：
项目目录 = 环境变量 PROJ，或当前目录（需含 project.json）。"""
import os, json, subprocess
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.abspath(os.environ.get("PROJ") or os.getcwd())
if not os.path.exists(os.path.join(W, "project.json")):
    raise SystemExit(f"未找到 {W}/project.json：请先 cd 到项目目录，或设置 PROJ=项目目录")
CFG = json.load(open(os.path.join(W, "project.json"), encoding="utf8"))
def P(*a): return os.path.join(W, *a)
def media_duration(path=None):
    path = path or P(CFG["media"])
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return float(out.strip())
