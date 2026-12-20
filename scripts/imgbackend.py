"""出图后端切换。IMG_BACKEND=codex（默认，调 Codex CLI）或 agent（由当前编程 Agent 用自带的生图工具出图，如 Copilot 的 image_generation）。
agent 模式：脚本只在工作目录写 prompt.txt 和 refs.txt（参考图绝对路径，每行一张），不生成；
Agent 读它们出图并存成同目录 result.png，然后重跑同一条命令，脚本会做尺寸检查、归档 vN.png 和后处理。"""
import os

AGENT = os.environ.get("IMG_BACKEND", "codex") == "agent"
PENDING = "待 Agent 出图：读 prompt.txt + refs.txt 生成 result.png 后重跑本命令"

def prepare(wd, imgs, text):
    os.makedirs(wd, exist_ok=True)
    open(os.path.join(wd, "prompt.txt"), "w", encoding="utf8").write(text)
    open(os.path.join(wd, "refs.txt"), "w", encoding="utf8").write("\n".join(os.path.abspath(i) for i in imgs) + "\n")

def fresh(wd):
    """result.png 是 Agent 新出的（还没归档成 vN.png）"""
    import glob, filecmp
    res = os.path.join(wd, "result.png")
    if not os.path.exists(res): return False
    vs = sorted(glob.glob(os.path.join(wd, "v*.png")), key=os.path.getmtime)
    return not vs or not filecmp.cmp(res, vs[-1], shallow=False)
