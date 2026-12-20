# skill 公共环境（被 run.sh 引用）。本机路径写在 skill 根目录的 env.local.sh（不进 git），格式同下方变量。
SKILL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[ -f "$SKILL/env.local.sh" ] && source "$SKILL/env.local.sh"
export PY="${PY:-python3}"                       # 主环境：python-pptx、pillow、numpy、opencv、rapidocr、faster-whisper、opencc
export VOICE_PY="${VOICE_PY:-python3}"           # 配音环境：f5-tts（只有 D 段克隆配音用）
export IMG_BACKEND="${IMG_BACKEND:-codex}"       # 出图后端：codex（Codex CLI）或 agent（当前 Agent 用自带生图工具，脚本只写 prompt.txt/refs.txt）
export CODEX="${CODEX:-codex}"                   # Codex CLI（A 段设计稿、B 段底图与对象板）
export PS="${PS:-/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe}"   # WSL 里调 Windows PowerPoint
export FONT_DIR="${FONT_DIR:-/mnt/c/Windows/Fonts}"                                  # 微软雅黑等字体（分组图、字幕）
export HF_HOME="${HF_HOME:-$SKILL/models/hf}" HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-0}"  # 语音模型缓存；下载完可设 1 离线运行
# 调 PowerPoint：加锁串行，参数路径转成 Windows 路径
pps() { local f="$1"; shift; local a=(); for x in "$@"; do a+=("$(wslpath -w "$x")"); done
        flock /tmp/ppt_render.lock "$PS" -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$SKILL/scripts/ps/$f")" "${a[@]}" | tr -d '\r'; }
