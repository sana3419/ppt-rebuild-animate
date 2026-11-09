# ppt-rebuild-animate：apply_anim.ps1
# 用途：由 scripts/env.sh 的 pps 从 WSL 调用（加锁串行）；不强杀 PowerPoint、不关闭用户已打开的演示文稿。
param([string]$src, [string]$dst, [string]$csv)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName "Microsoft.Office.Interop.PowerPoint"
$E = [Microsoft.Office.Interop.PowerPoint.MsoAnimEffect]
$DIR = [Microsoft.Office.Interop.PowerPoint.MsoAnimDirection]
$T = @{ "Whip"=3853; "CrossZoom"=3345; "ZoomIn"=3345; "Cube"=3914; "Vortex"=3863; "Conveyor"=3882; "Blinds"=770; "Push"=3853; "Fade"=1793 }
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($src, $false, $false, $false)
$rows = Import-Csv $csv
foreach ($r in $rows) {
  $s = $p.Slides.Item([int]$r.pos)
  if ($r.kind -eq "S") {
    $tr = $s.SlideShowTransition
    if ($r.trans) { $tr.EntryEffect = $T[$r.trans]; $tr.Duration = [double]$r.dur }
    $tr.AdvanceOnClick = 0; $tr.AdvanceOnTime = -1; $tr.AdvanceTime = [double]$r.advance
    continue
  }
  $sh = $s.Shapes.Item($r.name)
  $seq = $s.TimeLine.MainSequence
  $d = [double]$r.delay
  switch ($r.effect) {
    "wipe"  { $fx = $seq.AddEffect($sh, $E::msoAnimEffectWipe, 0, 2); $fx.EffectParameters.Direction = $DIR::msoAnimDirectionLeft; $dur = 0.3 }
    "arrow" { $fx = $seq.AddEffect($sh, $E::msoAnimEffectWipe, 0, 2); $fx.EffectParameters.Direction = $DIR::msoAnimDirectionLeft; $dur = 0.25 }
    "grow"  { $fx = $seq.AddEffect($sh, $E::msoAnimEffectWipe, 0, 2); $fx.EffectParameters.Direction = $DIR::msoAnimDirectionLeft; $dur = 0.45 }
    "wheel" { $fx = $seq.AddEffect($sh, $E::msoAnimEffectWheel, 0, 2); $dur = 0.8 }
    "fade"  { $fx = $seq.AddEffect($sh, $E::msoAnimEffectFade, 0, 2); $dur = 0.25 }
    "photo" { $fx = $seq.AddEffect($sh, $E::msoAnimEffectFadedZoom, 0, 2); $dur = 0.4 }
    default { $fx = $seq.AddEffect($sh, $E::msoAnimEffectFadedZoom, 0, 2); $dur = 0.35 }
  }
  $fx.Timing.Duration = $dur; $fx.Timing.TriggerDelayTime = $d
  if ($r.effect -eq "pop") {   # 关键数字：弹出后放大还原一次
    $em = $seq.AddEffect($sh, $E::msoAnimEffectGrowShrink, 0, 2)
    $sc = $em.Behaviors.Item(1).ScaleEffect; $sc.ByX = 108; $sc.ByY = 108
    $em.Timing.Duration = 0.3; $em.Timing.AutoReverse = -1
    $em.Timing.TriggerDelayTime = $d + $dur
  }
}
# 结尾：黑屏淡出
$last = $p.Slides.Add($p.Slides.Count + 1, 12)
$last.FollowMasterBackground = 0; $last.Background.Fill.Solid(); $last.Background.Fill.ForeColor.RGB = 0
$tr = $last.SlideShowTransition; $tr.EntryEffect = $T["Fade"]; $tr.Duration = 1.0; $tr.AdvanceOnClick = 0; $tr.AdvanceOnTime = -1; $tr.AdvanceTime = 0.5
$p.SaveAs($dst)
$p.Close(); $app.Quit()
"applied " + $rows.Count
