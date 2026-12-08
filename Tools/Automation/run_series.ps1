param([string]$Mode = "TDM", [int]$Count = 5, [string]$Tag = "series", [int]$Score = 0, [int]$Minutes = 4, [switch]$Idle, [string]$Skill = "0.5", [string]$Profile = "",
      [string]$Map = "L_QuarryOutpost_R4", [int]$Bots = 9, [string]$Difficulty = "Normal", [string]$Extra = "", [string]$Lot = "Lot24", [int]$Shots = 0,
      [string]$Checks = "C:/Dev/Projects/StrikeForce/Saved/Lot24/build/build_r4_checks.json", [string]$Bounds = "-7000,3400,-4400,4400")
# A series of matches played by the automatic player in one launch of the game (part autoseries of the probe), then the
# summary of the series: rhythm, balance, what the bots did as a team. Runs for about three minutes per match: start it
# in the background when Count is over 2.
#   -Mode TDM|DOM|DM   -Score limit (default 30 in TDM, 60 in DOM)   -Idle: the player stands still
#   -Extra "K=V;K=V": more variables for the probe (SF_SERIES_BALANCE=0, SF_SERIES_ORDERS=0)
#   Dockside: -Map L_Dockside -Checks C:/Dev/Projects/StrikeForce/Saved/Lot24/build/build_dock_checks.json -Bounds "-4200,4200,-4300,4300"
$P = "C:\Dev\Projects\StrikeForce"
Set-Location $P
if ($Score -le 0) { $Score = if ($Mode -eq "DOM") { 60 } else { 30 } }
$env_ = "SF_SERIES_COUNT=$Count;SF_SERIES_SHOTS=$Shots;SF_SERIES_SECONDS=" + ($Minutes * 60 + 40) + ";SF_AUTO_SKILL=$Skill"
if ($Idle) { $env_ += ";SF_AUTO_IDLE=1" }
# Lot 23: -Profile beginner|average|good, the named levels of the automatic player
if ($Profile) { $env_ += ";SF_AUTO_PROFILE=$Profile" }
if ($Extra) { $env_ += ";$Extra" }
$url = "/Game/Maps/$Map" + "?QuickMatch?Score=$Score" + "?Time=$Minutes" + "?Mode=$Mode" + "?Bots=$Bots" + "?Difficulty=$Difficulty" + "?Class=Assault"
$timeout = $Count * ($Minutes * 60 + 60) + 120
& "$P\Tools\Automation\run_probe.ps1" -Lot $Lot -Parts autoseries -Tag $Tag -Map $url -Checks $Checks -Bounds $Bounds -Timeout $timeout -Env $env_ | Select-String -Pattern "TIMEOUT|ANOTHER|NO RESULT"
python "$P\Tools\Automation\series_summary.py" "$P\Saved\$Lot\probe_$Tag.json"
