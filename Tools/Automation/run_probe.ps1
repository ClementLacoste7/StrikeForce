param([string]$Probe = "Tools/Tests/lot19_probe.py", [string]$Parts = "", [string]$Tag = "run", [string]$Map = "/Game/Maps/MainMenu",
      [string]$AiSeconds = "120", [string]$Checks = "", [string]$Bounds = "", [int]$ResX = 1920, [int]$ResY = 1080,
      [int]$Timeout = 900, [string]$ShotDir = "", [string]$Env = "", [string]$Lot = "Lot24", [string]$Volume = "0.0", [string]$SaveSet = "", [string]$Extra = "")
# Runs an in-game probe (-game, one Unreal instance at a time). The user's GameUserSettings.ini is saved before the run
# and put back after it. The probe writes Saved/<Lot>/probe_<tag>.json; its screenshots are renamed from the "shots"
# list of that file and moved to ShotDir (default Saved/<Lot>/shots/<tag>).
$P = "C:\Dev\Projects\StrikeForce"
$W = "$P\Saved\$Lot"
New-Item -ItemType Directory -Force "$W\logs", "$W\settings" | Out-Null
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1); "free RAM before launch: $free GB"
if (Get-Process UnrealEditor, UnrealEditor-Cmd, blender -ErrorAction SilentlyContinue) { "ANOTHER HEAVY INSTANCE IS RUNNING: not launched"; return }
$G = "$P\Saved\Config\WindowsEditor\GameUserSettings.ini"
# A launch stopped from outside never reaches the lines that put the settings and the save slots of the player back: the
# name of an unfinished launch stays in pending_restore.txt, and the next launch puts its backup back before anything else
$pending = "$W\settings\pending_restore.txt"
if (Test-Path $pending) {
  $old = ([string](Get-Content $pending -Raw)).Trim()
  if ($old -and (Test-Path "$W\settings\GameUserSettings.before_$old.ini")) {
    Copy-Item "$W\settings\GameUserSettings.before_$old.ini" $G -Force
    foreach ($slot in @("SF_Profile.sav", "SF_Progress.sav")) {
      if (Test-Path "$W\settings\saves_$old\$slot") { Copy-Item "$W\settings\saves_$old\$slot" "$P\Saved\SaveGames\$slot" -Force }
      elseif (Test-Path "$P\Saved\SaveGames\$slot") { Remove-Item "$P\Saved\SaveGames\$slot" }
    }
    "settings and save slots put back from the interrupted launch $old"
  }
  Remove-Item $pending
}
Copy-Item $G "$W\settings\GameUserSettings.before_$Tag.ini" -Force
# the save slots of the player (profile, progression) are saved too: a probe may choose weapons or set the experience
$SG = "$P\Saved\SaveGames"
$slots = @("SF_Profile.sav", "SF_Progress.sav")
New-Item -ItemType Directory -Force "$W\settings\saves_$Tag" | Out-Null
Get-ChildItem "$W\settings\saves_$Tag" -ErrorAction SilentlyContinue | Remove-Item
foreach ($slot in $slots) { if (Test-Path "$SG\$slot") { Copy-Item "$SG\$slot" "$W\settings\saves_$Tag\$slot" -Force } }
Set-Content $pending $Tag -Encoding ascii
# -SaveSet <name>: the slots this set held after its last launch replace those of the player for this launch (a test that
# closes the game and launches it again). The slots of the player are put back after the launch in every case
$set = "$W\settings\saveset_$SaveSet"
if ($SaveSet -and (Test-Path $set)) { foreach ($slot in $slots) { if (Test-Path "$set\$slot") { Copy-Item "$set\$slot" "$SG\$slot" -Force } elseif (Test-Path "$SG\$slot") { Remove-Item "$SG\$slot" } } }
$env:SF_PROBE_PARTS = $Parts
$env:SF_PROBE_TAG = $Tag
$env:SF_PROBE_DIR = $W
$env:SF_AI_SECONDS = $AiSeconds
$env:SF_CHECKS = $Checks
if ($Bounds) { $env:SF_BOUNDS = $Bounds } else { Remove-Item Env:SF_BOUNDS -ErrorAction SilentlyContinue }
# the variables given by -Env to an earlier launch of this same session must not reach this one (a series played with
# -Idle left SF_AUTO_IDLE=1 behind, and the two series that followed it were played by a player standing still)
if ($env:SF_ENV_KEYS) { foreach ($k in ($env:SF_ENV_KEYS -split ",")) { if ($k) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue } } }
$keys = @()
foreach ($kv in ($Env -split ";")) { if ($kv) { $k, $v = $kv -split "=", 2; Set-Item -Path "Env:$k" -Value $v; $keys += $k } }
$env:SF_ENV_KEYS = ($keys -join ",")
$SS = "$P\Saved\Screenshots\WindowsEditor"
Get-ChildItem $SS -Filter "*.png" -ErrorAction SilentlyContinue | Remove-Item
$ProbePath = ("$P/$Probe" -replace "\\", "/")
# Lot 24: -ForceRes keeps the window at ResX x ResY when the desktop is smaller (a screen switched off leaves Windows
# 1024 x 768, the captures came out at 853 x 640 and a measure of the frame rate would have been flattered)
$a = @("`"$P\StrikeForce.uproject`"", $Map, '-game', '-windowed', "-ResX=$ResX", "-ResY=$ResY", '-ForceRes', '-EnablePlugins=PythonScriptPlugin', "-ExecCmds=`"py $ProbePath`"", ("`"-ini:Engine:[Audio]:UnfocusedVolumeMultiplier=$Volume`""), '-nosplash', "-ABSLOG=$W\logs\$Tag.log")
# -Extra: more arguments for the game (Lot 23: "-UseFixedTimeStep -FPS=60", each frame is 1/60 s of game time even when a
# screenshot holds it longer, for the sequences filmed at the speed of the game)
if ($Extra) { $a += ($Extra -split " " | Where-Object { $_ }) }
$t0 = Get-Date
# video memory of the whole PC (MB) sampled every 2 s during the run by the NVIDIA tool, when it is installed
$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
$vramBefore = if ($smi) { [int](& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | Select-Object -First 1) } else { -1 }
$peak = $vramBefore
$p = Start-Process -FilePath "C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $a -PassThru
while (-not $p.WaitForExit(3000)) {
  if (((Get-Date) - $t0).TotalSeconds -gt $Timeout) { "TIMEOUT: stopping this game instance"; Stop-Process -Id $p.Id -Force; break }
  if ($smi) { $now = [int](& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | Select-Object -First 1); if ($now -gt $peak) { $peak = $now } }
}
if ($smi) { "video memory used on the PC: $vramBefore MB before the run, peak $peak MB during it (8188 MB card)" }
"exit " + $p.HasExited + " " + $p.ExitCode + " after " + [math]::Round(((Get-Date) - $t0).TotalMinutes, 1) + " min"
# Lot 24, cycle 34: the variables given by -Env are taken back once the game is closed. Left in the session they reached
# the package runs a chain launched after the probe: the films film_towndom_o and film_dock_o played with SF_ARMS_AIMBASE=0
# set for the probe C34_adsfire_off before them, the fix off
foreach ($k in $keys) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
Remove-Item Env:SF_ENV_KEYS -ErrorAction SilentlyContinue
Copy-Item "$W\settings\GameUserSettings.before_$Tag.ini" $G -Force
if ($SaveSet) { New-Item -ItemType Directory -Force $set | Out-Null; Get-ChildItem $set | Remove-Item; foreach ($slot in $slots) { if (Test-Path "$SG\$slot") { Copy-Item "$SG\$slot" "$set\$slot" -Force } } }
foreach ($slot in $slots) { if (Test-Path "$W\settings\saves_$Tag\$slot") { Copy-Item "$W\settings\saves_$Tag\$slot" "$SG\$slot" -Force } elseif (Test-Path "$SG\$slot") { Remove-Item "$SG\$slot" } }
Remove-Item $pending -ErrorAction SilentlyContinue
$json = "$W\probe_$Tag.json"
if (-not (Test-Path $json)) { "NO RESULT FILE $json"; return }
$j = Get-Content $json -Raw -Encoding utf8 | ConvertFrom-Json
if (-not $ShotDir) { $ShotDir = "$W\shots\$Tag" }
New-Item -ItemType Directory -Force $ShotDir | Out-Null
$files = @(Get-ChildItem $SS -Filter "ScreenShot*.png" -ErrorAction SilentlyContinue | Sort-Object Name)
"screenshots " + $files.Count + " names " + @($j.shots).Count
for ($i = 0; $i -lt $files.Count; $i++) { $n = if ($i -lt @($j.shots).Count) { $j.shots[$i] } else { "extra_$i" }; Move-Item $files[$i].FullName "$ShotDir\$n.png" -Force }
$j.errors
$j.steps | Select-Object -Last 4
$j.checks | ForEach-Object { ($(if ($_.ok) { "PASS" } else { "FAIL" })) + " " + $_.name + " | " + $_.detail.Substring(0, [Math]::Min(300, $_.detail.Length)) }
