param([string]$Name = "v1", [string]$Phase = "phase7", [switch]$NoBuild, [string]$Sheets = "all", [string]$BuildEnv = "", [string]$Lot = "Lot24")
# One look development round on Dockside: rebuild the map from its builder, capture the review cameras and the first
# person views in game, and lay the captures out as contact sheets (Saved/<Lot>/sheets/<phase>_<name>_*.jpg).
$P = "C:\Dev\Projects\StrikeForce"
$W = "$P\Saved\$Lot"
New-Item -ItemType Directory -Force "$W\build", "$W\sheets" | Out-Null
if (-not $NoBuild) {
  Remove-Item "$W\build\build_dock.txt" -ErrorAction SilentlyContinue
  & "$P\Tools\Automation\run_editor.ps1" -Script "C:/Dev/Projects/StrikeForce/Tools/MapBuilders/build_dockside.py" -Lot $Lot -Log "build_dock_$Name.log" -Timeout 560 -Env "SF_BUILD_REPORT=$W\build\build_dock.txt;SF_CHECKS_JSON=$W\build\build_dock_checks.json;SF_QUIT_EDITOR=1;$BuildEnv" | Select-String -Pattern "exit|ANOTHER"
  Get-Content "$W\build\build_dock.txt" | Select-String -Pattern "EXCEPTION|WARNING|FAIL|CHECKS|Traceback|CLASH" | ForEach-Object { $_.Line.Substring(0, [Math]::Min(220, $_.Line.Length)) } | Select-Object -First 30
}
$dir = "$W\shots\$Phase\$Name"
& "$P\Tools\Automation\run_probe.ps1" -Lot $Lot -Parts "tour" -Tag "${Phase}_$Name" -Map "/Game/Maps/L_Dockside?QuickMatch?Score=0?Time=0?Mode=TDM?Bots=1?NoAllies?Class=Assault" -Checks "C:/Dev/Projects/StrikeForce/Saved/$Lot/build/build_dock_checks.json" -Bounds "-4200,4200,-4300,4300" -ShotDir $dir -Timeout 400 | Select-String -Pattern "exit|errors|Traceback|screenshots|ANOTHER"
$T = "tour_L_Dockside"
$sets = @{
  "a" = @("${T}_01_Overview_SW", "${T}_02_Overview_NE", "${T}_03_Quay", "${T}_04_Crane", "${T}_11_Ship", "${T}_16_Quay_Mid", "${T}_05_Yard_Street", "${T}_06_Yard_Alley", "${T}_17_Yard_In");
  "b" = @("${T}_07_Terminal", "${T}_08_Office", "${T}_09_Gate", "${T}_10_Base", "${T}_12_Mast", "${T}_13_In_Office", "${T}_14_In_OfficeUp", "${T}_15_In_Workshop");
  "c" = @("view_p1_quay_from_base", "view_p2_yard_street", "view_p3_yard_alley", "view_p4_office_window", "view_p5_crane_view", "view_p6_terminal", "view_p7_office_room", "view_p8_gate_door")
}
foreach ($k in $sets.Keys | Sort-Object) {
  if ($Sheets -ne "all" -and $Sheets -notmatch $k) { continue }
  $files = $sets[$k] | ForEach-Object { "$dir\$_.png" } | Where-Object { Test-Path $_ }
  if ($files) { python "$P\Tools\Automation\contact_sheet.py" sheet "$W\sheets\${Phase}_${Name}_$k.jpg" 3 640 @files }
}
