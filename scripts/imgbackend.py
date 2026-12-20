"""出图后端切换。IMG_BACKEND=codex（默认，调 Codex CLI）或 agent（由当前编程 Agent 用自带的生图工具出图，如 Copilot 的 image_generation）。
agent 模式：脚本只在工作目录写 prompt.txt 和 refs.txt（参考图绝对路径，每行一张），不生成；
Agent 读它们出图并存成同目录 result.png，然后重跑同一条命令，脚本会做尺寸检查、归档 vN.png 和后处理。"""
import glob
import hashlib
import json
import os

AGENT = os.environ.get("IMG_BACKEND", "codex") == "agent"
PENDING = "待 Agent 出图：读 prompt.txt + refs.txt 生成 result.png 后重跑本命令"
REQUEST_FILE = ".agent-request.json"

def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def _request(imgs, text):
    refs = []
    for img in imgs:
        path = os.path.abspath(img)
        refs.append({"path": path, "sha256": _sha256(path) if os.path.isfile(path) else None})
    return {"prompt_sha256": hashlib.sha256(text.encode("utf8")).hexdigest(), "refs": refs}

def prepare(wd, imgs, text):
    os.makedirs(wd, exist_ok=True)
    open(os.path.join(wd, "prompt.txt"), "w", encoding="utf8").write(text)
    open(os.path.join(wd, "refs.txt"), "w", encoding="utf8").write("\n".join(os.path.abspath(i) for i in imgs) + "\n")
    res = os.path.join(wd, "result.png")
    state = {"request": _request(imgs, text), "result_before": _sha256(res) if os.path.isfile(res) else None}
    with open(os.path.join(wd, REQUEST_FILE), "w", encoding="utf8") as f:
        json.dump(state, f, ensure_ascii=False)

def fresh(wd, imgs=None, text=None):
    """result.png 是当前 Agent 请求新出的（还没归档成 vN.png）"""
    res = os.path.join(wd, "result.png")
    state_path = os.path.join(wd, REQUEST_FILE)
    if not os.path.isfile(res) or not os.path.isfile(state_path): return False
    try:
        with open(state_path, encoding="utf8") as f:
            state = json.load(f)
        if imgs is not None and text is not None and state["request"] != _request(imgs, text): return False
        current = _sha256(res)
        if current == state["result_before"]: return False
        versions = sorted(glob.glob(os.path.join(wd, "v*.png")), key=os.path.getmtime)
        return not versions or current != _sha256(versions[-1])
    except (OSError, KeyError, TypeError, ValueError):
        return False

def complete(wd):
    try:
        os.remove(os.path.join(wd, REQUEST_FILE))
    except FileNotFoundError:
        pass
