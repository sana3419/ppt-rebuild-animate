# ppt-rebuild-animate：export_states.ps1
# 用途：由 scripts/env.sh 的 pps 从 WSL 调用（加锁串行）；不强杀 PowerPoint、不关闭用户已打开的演示文稿。
param([string]$src, [string]$outdir, [string]$csv)
# 导出每页逐块的静态画面：pNN_00 = 只有底座，pNN_jj = 显示前 jj 块
$ErrorActionPreference = "Stop"
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($src, $true, $false, $false)
$rows = Import-Csv $csv | Where-Object { $_.kind -eq "B" }
foreach ($g in ($rows | Group-Object pos)) {
  $k = [int]$g.Name; $s = $p.Slides.Item($k)
  $names = @($g.Group | ForEach-Object { $_.name })
  foreach ($n in $names) { $s.Shapes.Item($n).Visible = 0 }
  $s.Export(("{0}\p{1:D2}_00.png" -f $outdir, $k), "PNG", 1920, 1080)
  $j = 0
  foreach ($n in $names) {
    $j++; $s.Shapes.Item($n).Visible = -1
    $s.Export(("{0}\p{1:D2}_{2:D2}.png" -f $outdir, $k, $j), "PNG", 1920, 1080)
  }
}
$p.Close()
"exported"
