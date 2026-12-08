param([string]$Name = "v1", [string]$Phase = "phase7", [switch]$NoBuild, [string]$Sheets = "all", [string]$BuildEnv = "", [string]$Lot = "Lot24")
# One look development round on Varnovo (Lot 24): rebuild the map from its builder, capture the review cameras and the first
# person views in game, and lay the captures out as contact sheets (Saved/<Lot>/sheets/<phase>_<name>_*.jpg).
$P = "C:\Dev\Projects\StrikeForce"
$W = "$P\Saved\$Lot"
New-Item -ItemType Directory -Force "$W\build", "$W\sheets" | Out-Null
if (-not $NoBuild) {
  Remove-Item "$W\build\build_town.txt" -ErrorAction SilentlyContinue
  & "$P\Tools\Automation\run_editor.ps1" -Script "C:/Dev/Projects/StrikeForce/Tools/MapBuilders/build_varnovo.py" -Lot $Lot -Log "build_town_$Name.log" -Timeout 560 -Env "SF_BUILD_REPORT=$W\build\build_town.txt;SF_CHECKS_JSON=$W\build\build_town_checks.json;SF_QUIT_EDITOR=1;$BuildEnv" | Select-String -Pattern "exit|ANOTHER"
  Get-Content "$W\build\build_town.txt" | Select-String -Pattern "EXCEPTION|WARNING|FAIL|CHECKS|Traceback|CLASH" | ForEach-Object { $_.Line.Substring(0, [Math]::Min(220, $_.Line.Length)) } | Select-Object -First 30
}
$dir = "$W\shots\$Phase\$Name"
& "$P\Tools\Automation\run_probe.ps1" -Lot $Lot -Parts "tour" -Tag "${Phase}_$Name" -Map "/Game/Maps/L_Varnovo?QuickMatch?Score=0?Time=0?Mode=TDM?Bots=1?NoAllies?Class=Assault" -Checks "C:/Dev/Projects/StrikeForce/Saved/$Lot/build/build_town_checks.json" -Bounds "-4200,4200,-4400,4400" -ShotDir $dir -Timeout 400 | Select-String -Pattern "exit|errors|Traceback|screenshots|ANOTHER"
$T = "tour_L_Varnovo"
$sets = @{
  "a" = @("${T}_01_Overview_SW", "${T}_02_Overview_NE", "${T}_03_Garages", "${T}_04_GarageCross", "${T}_12_GarageYard", "${T}_05_Street", "${T}_06_Square", "${T}_11_Monument", "${T}_10_Base");
  "b" = @("${T}_07_Courtyard", "${T}_08_Block", "${T}_09_Grocery", "${T}_13_In_Block", "${T}_14_In_BlockTop", "${T}_15_In_Shop", "${T}_16_In_ShopUp");
  "c" = @("view_p1_garages", "view_p2_street", "view_p3_square", "view_p4_block_window", "view_p5_courtyard", "view_p6_garage_yard", "view_p7_flat_room", "view_p8_shop")
}
foreach ($k in $sets.Keys | Sort-Object) {
  if ($Sheets -ne "all" -and $Sheets -notmatch $k) { continue }
  $files = $sets[$k] | ForEach-Object { "$dir\$_.png" } | Where-Object { Test-Path $_ }
  if ($files) { python "$P\Tools\Automation\contact_sheet.py" sheet "$W\sheets\${Phase}_${Name}_$k.jpg" 3 640 @files }
}
