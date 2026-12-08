param([string]$Prefix = "REG", [string]$Only = "", [string]$Lot = "Lot24")
# Every in-game probe of Lot 22 (and the maps of the lots after it), one launch after the other (one Unreal instance at a time), then one line per launch:
# checks passed, checks failed, errors. About 35 minutes: start it in the background.
# The bot match of the two spawn launches lasts 6 minutes: over 150 s the share of the bots upstairs (about 2 to 4 %) and
# the share of the least used third of the map fall on either side of their thresholds from one match to the next.
#   -Prefix  first part of the tags (Saved/<Lot>/probe_<Prefix>_<name>.json)
#   -Only    names of the launches to run, separated by commas (all by default)
$P = "C:\Dev\Projects\StrikeForce"
Set-Location $P
$CR = "C:/Dev/Projects/StrikeForce/Saved/$Lot/build/build_r4_checks.json"; $BR = "-7000,3400,-4400,4400"
$CD = "C:/Dev/Projects/StrikeForce/Saved/$Lot/build/build_dock_checks.json"; $BD = "-4200,4200,-4300,4300"
$CT = "C:/Dev/Projects/StrikeForce/Saved/$Lot/build/build_town_checks.json"; $BT = "-4200,4200,-4400,4400"
$R4 = "/Game/Maps/L_QuarryOutpost_R4?QuickMatch?Score=200?Time=20?Mode=TDM?Bots=9?Difficulty=Normal?Class=Assault"
$R4s = "/Game/Maps/L_QuarryOutpost_R4?QuickMatch?Score=75?Time=10?Mode=TDM?Bots=9?Difficulty=Normal?Class=Assault"
$DK = "/Game/Maps/L_Dockside?QuickMatch?Score=200?Time=20?Mode=TDM?Bots=9?Difficulty=Normal?Class=Assault"
$DKs = "/Game/Maps/L_Dockside?QuickMatch?Score=75?Time=10?Mode=TDM?Bots=9?Difficulty=Normal?Class=Assault"
$VN = "/Game/Maps/L_Varnovo?QuickMatch?Score=200?Time=20?Mode=TDM?Bots=9?Difficulty=Normal?Class=Assault"
$VNs = "/Game/Maps/L_Varnovo?QuickMatch?Score=75?Time=10?Mode=TDM?Bots=9?Difficulty=Normal?Class=Assault"
$MENU = "/Game/Maps/MainMenu"
# Lot 24: Domination, where the flags hold the bots on the ground (the upper floors over the flags, phase 3)
$R4D = "/Game/Maps/L_QuarryOutpost_R4?QuickMatch?Score=1000?Time=20?Mode=DOM?Bots=9?Difficulty=Normal?Class=Assault"
$DKD = "/Game/Maps/L_Dockside?QuickMatch?Score=1000?Time=20?Mode=DOM?Bots=9?Difficulty=Normal?Class=Assault"
# name, parts, map, checks, bounds, timeout, environment, seconds of the bot match
$runs = @(
  @("r4_map", "map,los", $R4s, $CR, $BR, 700, "", "120"),
  @("r4_spawn", "spawn,aimatch", $R4, $CR, $BR, 1000, "", "360"),
  @("r4_perf", "perf", $R4, $CR, $BR, 500, "", "120"),
  @("r4_anim", "tpweapons,anim,intro", $R4, $CR, $BR, 600, "", "120"),
  @("r4_weapons", "weaponsheet", $R4, $CR, $BR, 700, "", "120"),
  @("r4_replay", "replay", $R4s, $CR, $BR, 420, "", "120"),
  @("r4_streaks", "streaks", $R4, $CR, $BR, 500, "SF_LOOP_VIEW=p5_rim_overlook", "120"),
  @("r4_armeddrone", "armeddrone", $R4, $CR, $BR, 500, "SF_LOOP_VIEW=p5_rim_overlook", "120"),
  @("r4_end", "endscreen", $R4, $CR, $BR, 420, "", "120"),
  @("r4_mix", "dynmix", $R4, $CR, $BR, 500, "", "120"),
  # its own launch: after the mix test the player has just respawned, and the glass test would shoot with a pawn that
  # is no longer his
  @("r4_glass", "glass", $R4, $CR, $BR, 420, "", "120"),
  @("r4_strikeflee", "strikeflee", $R4, $CR, $BR, 420, "", "120"),
  @("r4_lefthand", "lefthand", $R4, $CR, $BR, 300, "", "120"),
  @("menu", "menustage,armory", $MENU, "", "", 420, "", "120"),
  @("dock_map", "map,los", $DKs, $CD, $BD, 700, "", "120"),
  @("dock_spawn", "spawn,aimatch", $DK, $CD, $BD, 1000, "SF_LANE_X=-1550,1350", "360"),
  @("dock_perf", "perf", $DK, $CD, $BD, 500, "SF_PERF_VIEWS=p2_yard_street,p5_crane_view,p6_terminal", "120"),
  # Lot 24: Varnovo, the town
  @("town_map", "map,los", $VNs, $CT, $BT, 700, "", "120"),
  @("town_spawn", "spawn,aimatch", $VN, $CT, $BT, 1000, "SF_LANE_X=-1450,1450", "360"),
  @("town_perf", "perf", $VN, $CT, $BT, 500, "SF_PERF_VIEWS=p2_street,p3_square,p5_courtyard,p6_garage_yard", "120"),
  # Lot 24: the bots upstairs in Domination
  @("r4_dom", "aimatch", $R4D, $CR, $BR, 1000, "", "360"),
  @("dock_dom", "aimatch", $DKD, $CD, $BD, 1000, "SF_LANE_X=-1550,1350", "360")
)
$wanted = @($Only -split "," | Where-Object { $_ })
$lines = @()
foreach ($r in $runs) {
  if ($wanted.Count -and ($wanted -notcontains $r[0])) { continue }
  $tag = "${Prefix}_" + $r[0]
  $json = "$P\Saved\$Lot\probe_$tag.json"
  Remove-Item $json -ErrorAction SilentlyContinue
  $a = @{ Parts = $r[1]; Tag = $tag; Map = $r[2]; Timeout = $r[5]; AiSeconds = $r[7]; Lot = $Lot }
  if ($r[3]) { $a.Checks = $r[3] }
  if ($r[4]) { $a.Bounds = $r[4] }
  if ($r[6]) { $a.Env = $r[6] }
  $out = & "$P\Tools\Automation\run_probe.ps1" @a
  $vram = @($out | Where-Object { "$_" -like "video memory*" } | Select-Object -Last 1)
  if (Test-Path $json) {
    $j = Get-Content $json -Raw -Encoding utf8 | ConvertFrom-Json
    $ok = @($j.checks | Where-Object { $_.ok }).Count
    $bad = @($j.checks | Where-Object { -not $_.ok })
    $line = "{0,-16} {1,3} passed {2,2} failed {3} errors" -f $r[0], $ok, $bad.Count, @($j.errors).Count
    $lines += $line
    if ($vram -and $r[1] -eq "perf") { $lines += "    " + $vram[0] }
    foreach ($b in $bad) { $lines += "    FAIL " + $b.name + " | " + $b.detail.Substring(0, [Math]::Min(260, $b.detail.Length)) }
    foreach ($e in @($j.errors)) { $lines += "    ERROR " + ([string]$e).Substring(0, [Math]::Min(260, ([string]$e).Length)) }
  } else {
    $lines += "{0,-16} NO RESULT FILE" -f $r[0]
  }
}
$lines | Set-Content "$P\Saved\$Lot\regression_$Prefix.txt" -Encoding utf8
$lines
