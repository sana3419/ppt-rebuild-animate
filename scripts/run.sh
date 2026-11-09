#!/bin/bash
# 统一入口：在项目目录下运行  $SKILL/scripts/run.sh <命令> [参数]
#   fonts [关键词]  检查项目用到的字体是否已装、能否嵌入；带关键词则搜索已装字体
#   embed-fonts 文件.pptx  PowerPoint 另存一份嵌入字体的副本（换电脑放映不丢字体）
#   py 脚本名 [参数]  用本机配置的主环境运行 scripts/ 下的单个脚本（如 py dump_text.py s05）
#   —— A 段：做 PPT + Codex 出设计图 ——
#   plan-seed       美化分支：从原 PPT 取文字 → design/plan.draft.json
#   design samples|pages [ids] [-n 并发] [--dry] [--force]   Codex 出风格样张 / 正式设计稿
#   sheet           生成 design/设计稿总览.html
#   verify-text [ids]  设计稿文字 vs 规划单 → design/文字核对.md
#   —— B 段：提取成可编辑 PPT ——
#   ocr pNN[,pNN]   设计稿文字定位，对到规划单原文 → design/pages/pNN/ocr.json
#   plate base|plate|real pNN[,pNN] [--force] [--dry]   Codex 出纯背景 / 色键对象板（自动切片）/ 写实背景
#   export-slides   文本框型 PPT：导出原样截图 slides/ 和清空文本框的底图 slides_clean/
#   render sNN      构建单页样板并渲染，输出 render/sNN/{new,compare}.jpg
#   deck            合成整份重排版 PPT → output/重排版.pptx
#   —— C 段：动画版 PPT（点击触发，现场放映） ——
#   script-from-notes  从 PPT 备注生成 input/讲稿.txt（按页分段、每行一句）
#   confirm         生成分组确认页 anim/分组确认.html（有录音时显示开讲时间）
#   anim-ppt [--chain]  分组底稿 → 写入点击动画与转场 → output/动画版-点击.pptx（--chain：每页点一下依次弹出 → output/动画版-连播.pptx）
#   —— D 段：视频 + 配音 ——
#   asr             语音识别 + 讲稿逐句对齐 → anim/lines_timed.json
#   voice-clone --ref 参考.wav --ref-text "…" [--only 1-5]   整份克隆配音 → input/配音.wav + anim/lines_timed.json
#   voice-patch --old "原句片段" --new "新句"                 录音里局部改句，等长替换（先 asr）→ input/<原名>-改句.wav
#   voice-edit 改稿.json      删字、换句、插句、页间加停顿，允许改总时长（先 asr，改完再 asr）→ input/<原名>-改稿.wav
#   anim            D 段全流程：分组底稿 → 时间表 → 逐块画面 → 定时动画版PPT → 合成 → 音频 → 字幕 → 自检
#   compose-only    只重新合成视频＋音频＋字幕＋自检（改了效果/过渡参数时用）
set -e
source "$(dirname "$0")/env.sh"
export PROJ="${PROJ:-$PWD}"; cd "$PROJ"
[ -f project.json ] || { echo "当前目录不是项目目录（缺 project.json）"; exit 1; }
cfg() { $PY -c "import json;print(json.load(open('project.json'))$1)"; }
mux() {
  local END; END=$($PY -c "import json;print(json.load(open('anim/meta.json'))['audio_end']+1.45)")
  ffmpeg -v error -y -i anim/_无声.mp4 -i "$(cfg "['media']")" -map 0:v -map 1:a -c:v copy -af apad -c:a aac -b:a 192k -t "$END" -movflags +faststart output/动画版.mp4
  $PY "$SKILL/scripts/make_srt.py"
  mkdir -p anim/fonts; [ -f anim/fonts/msyhbd.ttc ] || cp "$FONT_DIR/msyhbd.ttc" anim/fonts/
  (cd anim && ffmpeg -v error -y -i ../output/动画版.mp4 -vf "subtitles=字幕.srt:fontsdir=fonts:force_style='FontName=Microsoft YaHei UI,Bold=1,FontSize=14,PrimaryColour=&H00FFFFFF,BackColour=&H64000000,OutlineColour=&H64000000,BorderStyle=3,Outline=4,Shadow=0,MarginV=24'" -c:v libx264 -preset medium -crf 18 -c:a copy -movflags +faststart ../output/动画版-字幕.mp4)
  cp anim/字幕.srt output/字幕.srt
}
case "$1" in render|deck|asr|confirm|anim|compose-only) mkdir -p output anim ;; esac
case "$1" in
  render)
    s=$2; $PY "$SKILL/scripts/build_ppt.py" "render/$s.pptx" "$s" 2>/dev/null || { mkdir -p render; $PY "$SKILL/scripts/build_ppt.py" "render/$s.pptx" "$s"; }
    mkdir -p "render/$s"; pps render.ps1 "$PROJ/render/$s.pptx" "$PROJ/render/$s" | tail -1
    $PY - "$s" <<'PY'
import sys
from PIL import Image
s = sys.argv[1]
a = Image.open(f"render/{s}/r01.png").convert("RGB").resize((1600, 900)); import os
ref = f"slides/{s}.png" if os.path.exists(f"slides/{s}.png") else f"design/pages/{s}/result.png"   # 设计稿项目对照设计稿
b = Image.open(ref).convert("RGB").resize((1600, 900))
a.save(f"render/{s}/new.jpg", quality=85); c = Image.new("RGB", (1600, 1810), "white"); c.paste(b, (0, 0)); c.paste(a, (0, 910)); c.save(f"render/{s}/compare.jpg", quality=85)
print(f"render/{s}/new.jpg  render/{s}/compare.jpg")
PY
    ;;
  deck)
    $PY "$SKILL/scripts/build_ppt.py" output/重排版.pptx $($PY -c "import json;print(' '.join(json.load(open('project.json'))['order']))") ;;
  asr)
    $PY "$SKILL/scripts/asr.py" && $PY "$SKILL/scripts/align.py" ;;
  confirm)
    $PY "$SKILL/scripts/build_confirm.py" ;;
  anim)
    $PY "$SKILL/scripts/build_anim.py" anim/动画底稿.pptx
    $PY "$SKILL/scripts/timeline.py" > anim/timeline.log
    $PY - <<'PY'
import json
tl = json.load(open('anim/timeline.json')); rows = ["kind,pos,name,effect,delay,trans,dur,advance"]
for sl in tl:
    rows.append(f"S,{sl['pos']},,,0,{sl['trans'] or ''},{sl['D']},{sl['advance']}")
    for b in sl['blocks']: rows.append(f"B,{sl['pos']},{b['group']},{b['effect']},{b['delay']},,,")
open('anim/timeline.csv', 'w').write("\n".join(rows))
PY
    mkdir -p anim/states; rm -f anim/states/*.png
    pps export_states.ps1 "$PROJ/anim/动画底稿.pptx" "$PROJ/anim/states" "$PROJ/anim/timeline.csv"
    pps apply_anim.ps1 "$PROJ/anim/动画底稿.pptx" "$PROJ/output/动画版.pptx" "$PROJ/anim/timeline.csv"
    $PY "$SKILL/scripts/compose.py" anim/_无声.mp4 2>/dev/null
    mux; $PY "$SKILL/scripts/verify2.py" output/动画版.mp4 ;;
  compose-only)
    $PY "$SKILL/scripts/timeline.py" > anim/timeline.log
    $PY "$SKILL/scripts/compose.py" anim/_无声.mp4 2>/dev/null; mux; $PY "$SKILL/scripts/verify2.py" output/动画版.mp4 ;;
  script-from-notes) $PY "$SKILL/scripts/notes_script.py" ;;
  anim-ppt)
    mkdir -p anim output
    $PY "$SKILL/scripts/build_anim.py" anim/动画底稿.pptx
    if [ "$2" = "--chain" ]; then $PY "$SKILL/scripts/pptx_timing.py" anim/动画底稿.pptx output/动画版-连播.pptx --chain
    else $PY "$SKILL/scripts/pptx_timing.py" anim/动画底稿.pptx output/动画版-点击.pptx; fi ;;
  py) $PY "$SKILL/scripts/$2" "${@:3}" ;;
  fonts) $PY "$SKILL/scripts/fonts_check.py" "${@:2}" ;;
  embed-fonts)   # 先在文件里打开「保存时嵌入字体」开关，再让 PowerPoint 另存（只靠 SaveAs 的参数不会嵌入）
    f="$PROJ/$2"; t="${f%.pptx}-_embed.pptx"
    $PY -c "import sys;from pptx import Presentation;p=Presentation(sys.argv[1]);e=p.part._element;e.set('embedTrueTypeFonts','1');e.set('saveSubsetFonts','1');p.save(sys.argv[2])" "$f" "$t"
    pps embed_fonts.ps1 "$t" "${f%.pptx}-嵌入字体.pptx"; rm -f "$t" ;;
  export-slides) pps export_clean.ps1 "$PROJ/$(cfg "['source_pptx']")" "$PROJ" ;;
  plan-seed) $PY "$SKILL/scripts/plan_from_pptx.py" "${@:2}" ;;
  ocr) $PY "$SKILL/scripts/ocr_page.py" "${@:2}" ;;
  plate) $PY "$SKILL/scripts/run_plate.py" "${@:2}" ;;
  voice-clone) mkdir -p anim input; $VOICE_PY "$SKILL/scripts/voice/clone.py" "${@:2}" ;;
  voice-patch) mkdir -p anim input; $VOICE_PY "$SKILL/scripts/voice/patch.py" "${@:2}" ;;
  voice-edit) mkdir -p anim input; $VOICE_PY "$SKILL/scripts/voice/edit.py" "${@:2}" ;;
  design) $PY "$SKILL/scripts/run_design.py" "${@:2}" && $PY "$SKILL/scripts/design_sheet.py" ;;
  sheet) $PY "$SKILL/scripts/design_sheet.py" ;;
  verify-text) $PY "$SKILL/scripts/verify_text.py" "${@:2}" ;;
  *) sed -n '2,27p' "$0" ;;
esac
