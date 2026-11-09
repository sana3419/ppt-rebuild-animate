# ppt-rebuild-animate：embed_fonts.ps1
# 用途：由 scripts/env.sh 的 pps 从 WSL 调用（加锁串行）；只开关自己打开的副本，不动用户已打开的演示文稿。
param([string]$src, [string]$dst)
# 另存一份嵌入字体的副本：输入文件已由 run.sh 打开 embedTrueTypeFonts 开关（OTF/CFF 和禁止嵌入的字体嵌不进去）
$ErrorActionPreference = "Stop"
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($src, $true, $false, $false)
$p.SaveAs($dst, 24, -1)   # 24 = pptx，-1 = msoTrue 嵌入字体
$p.Close()
"saved $dst"
