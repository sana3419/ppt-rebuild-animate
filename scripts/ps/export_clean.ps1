# ppt-rebuild-animate：export_clean.ps1（文本框型 PPT 的 B1）
# 用途：由 scripts/env.sh 的 pps 从 WSL 调用（加锁串行）；只开关自己的副本，不动用户已打开的演示文稿。
param([string]$src, [string]$proj)
# 导出每页 4K 截图两份：slides/sNN.png 原样，slides_clean/sNN.png 清空所有文本框后的底图
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force "$proj\slides", "$proj\slides_clean" | Out-Null
$app = New-Object -ComObject PowerPoint.Application
$tmp = "$proj\_clean_tmp.pptx"
Copy-Item $src $tmp -Force
$p = $app.Presentations.Open($tmp, $false, $false, $false)
$i = 0
foreach ($s in $p.Slides) { $i++; $s.Export(("{0}\slides\s{1:D2}.png" -f $proj, $i), "PNG", 3840, 2160) }
function Strip($shapes) {
  for ($k = $shapes.Count; $k -ge 1; $k--) {
    $sh = $shapes.Item($k)
    if ($sh.Type -eq 6) { Strip $sh.GroupItems; continue }
    if ($sh.HasTextFrame -and $sh.TextFrame.HasText) { $sh.TextFrame.TextRange.Text = "" }
  }
}
$i = 0
foreach ($s in $p.Slides) { $i++; Strip $s.Shapes; $s.Export(("{0}\slides_clean\s{1:D2}.png" -f $proj, $i), "PNG", 3840, 2160) }
$p.Close(); Remove-Item $tmp
"exported $i"
