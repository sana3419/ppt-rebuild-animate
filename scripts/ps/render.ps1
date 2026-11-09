# ppt-rebuild-animate：render.ps1
# 用途：由 scripts/env.sh 的 pps 从 WSL 调用（加锁串行）；不强杀 PowerPoint、不关闭用户已打开的演示文稿。
param([string]$pptx, [string]$outdir)
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($pptx, $true, $false, $false)
$i = 0
foreach ($s in $p.Slides) { $i++; $s.Export(("{0}\r{1:D2}.png" -f $outdir, $i), "PNG", 3840, 2160) }
$p.Close()
"rendered $i"
