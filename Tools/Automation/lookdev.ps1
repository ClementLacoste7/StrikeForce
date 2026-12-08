param([string]$Name = "v1", [string]$Phase = "phase2", [switch]$NoBuild, [string]$Sheets = "all", [string]$BuildEnv = "", [string]$Lot = "Lot24")
# One look development round on Quarry Outpost R4: rebuild the map from its builder, capture the review cameras and the
# first person views in game, and lay the captures out as contact sheets (Saved/<Lot>/sheets/<phase>_<name>_*.jpg).
$P = "C:\Dev\Projects\StrikeForce"
$W = "$P\Saved\$Lot"
New-Item -ItemType Directory -Force "$W\build", "$W\sheets" | Out-Null
if (-not $NoBuild) {
  Remove-Item "$W\build\build_r4.txt" -ErrorAction SilentlyContinue
  & "$P\Tools\Automation\run_editor.ps1" -Script "C:/Dev/Projects/StrikeForce/Tools/MapBuilders/build_quarry_outpost_r4.py" -Lot $Lot -Log "build_$Name.log" -Timeout 560 -Env "SF_BUILD_REPORT=$W\build\build_r4.txt;SF_SCREENSHOTS=;$BuildEnv" | Select-String -Pattern "exit|ANOTHER"
  Get-Content "$W\build\build_r4.txt" | Select-String -Pattern "EXCEPTION|WARNING|FAIL|CHECKS|Traceback" | ForEach-Object { $_.Line.Substring(0, [Math]::Min(220, $_.Line.Length)) } | Select-Object -First 12
}
$dir = "$W\shots\$Phase\$Name"
& "$P\Tools\Automation\run_probe.ps1" -Lot $Lot -Parts "tour" -Tag "${Phase}_$Name" -Map "/Game/Maps/L_QuarryOutpost_R4?QuickMatch?Score=0?Time=0?Mode=TDM?Bots=1?NoAllies?Class=Assault" -Checks "C:/Dev/Projects/StrikeForce/Saved/$Lot/build/build_r4_checks.json" -Bounds "-7000,3400,-4400,4400" -ShotDir $dir -Timeout 400 | Select-String -Pattern "exit|errors|Traceback|screenshots|ANOTHER"
$T = "tour_L_QuarryOutpost_R4"
$sets = @{
  "a" = @("${T}_01_Overview_SW", "${T}_02_Overview_NE", "${T}_04_Lane_A", "${T}_19_LaneA_Eye", "${T}_05_Lane_B", "${T}_16_LaneB_Backlit", "${T}_17_LaneC_Street", "${T}_07_Center", "${T}_06_Lane_C");
  "b" = @("${T}_13_In_Barracks", "${T}_14_In_TowerUp", "${T}_15_In_Garage", "${T}_18_In_CrusherUp", "${T}_09_Barracks", "${T}_10_Garage", "${T}_11_Tower", "${T}_12_Crusher", "${T}_20_Base_Exit");
  "c" = @("view_p1_lane_b_from_base", "view_p2_lane_c_yard", "view_p3_lane_a_plateau", "view_p4_barracks_window", "view_p5_rim_overlook", "view_p6_lane_b_backlit", "view_p7_barracks_room", "view_p8_command_post_door", "${T}_08_Rim")
}
foreach ($k in $sets.Keys | Sort-Object) {
  if ($Sheets -ne "all" -and $Sheets -notmatch $k) { continue }
  $files = $sets[$k] | ForEach-Object { "$dir\$_.png" } | Where-Object { Test-Path $_ }
  if ($files) { python "$P\Tools\Automation\contact_sheet.py" sheet "$W\sheets\${Phase}_${Name}_$k.jpg" 3 640 @files }
}
