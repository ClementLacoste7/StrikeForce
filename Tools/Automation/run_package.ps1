param([string]$Url = "/Game/Maps/L_QuarryOutpost_R4?QuickMatch?Score=30?Time=4?Mode=TDM?Bots=9?Difficulty=Normal?Class=Assault?AutoPlay?AutoTag=pkg?AutoShots=0?AutoQuit",
      [string]$Tag = "pkg", [int]$Timeout = 600, [string]$Out = "", [int]$MasterVolume = 0,
      [int]$ResX = 1920, [int]$ResY = 1080, [string]$Lot = "Lot24", [switch]$Shipping, [switch]$UrlFirst, [string]$Extra = "", [switch]$Fullscreen,
      [switch]$FilmsStay, [switch]$AutoMatch)
# Runs the packaged game (no editor) on a level address and waits for it to close by itself: a match played by the
# automatic player (?AutoPlay?AutoQuit), or an endurance run (?AutoLoop=30). One heavy process at a time.
#   The settings of the package are written first: windowed, general volume at $MasterVolume percent (0: the sound code
#   runs, nothing is heard). The memory of the process is read every 5 s into Saved/<Lot>/package/<Tag>_memory.csv.
#   The journals of the automatic player are copied from the package to Saved/<Lot>/package.
#   The package is left as it was found: the settings and the save slots it had before the run are put back after it;
#   those written by the run (muted sound, a window, the experience of automatic matches) are moved to
#   Saved/<Lot>/package/<Tag>_left, so the player who launches the package gets his own settings and progression.
#   -Shipping: the Shipping package (default folder Work/Lot24/package_shipping). The address goes through
#   -SFAutoMatch (UStrikeForceGameInstance::OnStart), and the saved folder of the user (%LOCALAPPDATA%\StrikeForce\Saved),
#   where a Shipping build may keep its settings and saves, is handled like the one of the package. -UrlFirst gives the
#   address as the first argument instead, as a Development package takes it (to check what a Shipping build does).
#   -Fullscreen (Lot 24): a borderless window over the whole screen instead of a window, for the demo videos filmed from
#   the desktop (Tools/Automation/capture_match.ps1).
#   -FilmsStay (Lot 24): the folders of screenshots do not come to the project (a film of a match is 2 GB of frames: they
#   would fill disk C) but go to D:\StrikeForce_Storage\Work\<Lot>\films, on the disk of the package (a move, not a
#   copy); the next package empties its own folder. Only the journals and the sound come to the project.
#   -Extra: more arguments for the game, separated by spaces (Lot 23: "-UseFixedTimeStep -FPS=60" so that a screenshot
#   at every frame, with ?AutoShots=0.01, films the motion of a packaged game frame by frame).
$P = "C:\Dev\Projects\StrikeForce"
$W = "$P\Saved\$Lot\package"
if (-not $Out) { $Out = if ($Shipping) { "D:\StrikeForce_Storage\Work\$Lot\package_shipping" } else { "D:\StrikeForce_Storage\Work\$Lot\package" } }
New-Item -ItemType Directory -Force $W | Out-Null
if (Get-Process UnrealEditor, UnrealEditor-Cmd, blender, StrikeForce -ErrorAction SilentlyContinue) { "ANOTHER HEAVY INSTANCE IS RUNNING: not launched"; return }
$exe = Get-ChildItem $Out -Recurse -Filter "StrikeForce.exe" -ErrorAction SilentlyContinue | Where-Object { $_.Directory.Name -eq "Windows" } | Select-Object -First 1
if (-not $exe) { $exe = Get-ChildItem $Out -Recurse -Filter "StrikeForce.exe" -ErrorAction SilentlyContinue | Select-Object -First 1 }
if (-not $exe) { "NO PACKAGE in $Out"; return }
$root = $exe.Directory.FullName
$roots = @("$root\StrikeForce\Saved")
$userRoot = "$env:LOCALAPPDATA\StrikeForce\Saved"
$userRootExisted = Test-Path $userRoot
if ($Shipping) { $roots += $userRoot }
$kept = "$W\${Tag}_kept"; $left = "$W\${Tag}_left"
New-Item -ItemType Directory -Force $kept, $left | Out-Null
Get-ChildItem $kept, $left -Recurse -File -ErrorAction SilentlyContinue | Remove-Item
$mode = if ($Fullscreen) { 1 } else { 2 }
$ini = @("[/Script/StrikeForce.StrikeForceUserSettings]", "MasterVolume=$MasterVolume", "bUseVSync=False", "ResolutionSizeX=$ResX", "ResolutionSizeY=$ResY",
         "LastUserConfirmedResolutionSizeX=$ResX", "LastUserConfirmedResolutionSizeY=$ResY", "FullscreenMode=$mode", "LastConfirmedFullscreenMode=$mode", "PreferredFullscreenMode=$mode", "Version=5")
$mine = @()
for ($i = 0; $i -lt $roots.Count; $i++) {
  $saved = $roots[$i]
  New-Item -ItemType Directory -Force "$saved\Config\Windows", "$kept\$i", "$left\$i" | Out-Null
  foreach ($rel in @("Config\Windows\GameUserSettings.ini", "SaveGames\SF_Profile.sav", "SaveGames\SF_Progress.sav")) {
    $f = "$saved\$rel"
    $mine += , @($i, $f)
    if (Test-Path $f) { Copy-Item $f "$kept\$i\$(Split-Path $f -Leaf)" -Force }
  }
  [System.IO.File]::WriteAllLines("$saved\Config\Windows\GameUserSettings.ini", $ini)
  Get-ChildItem "$saved\AutoPlay" -Filter "$Tag*" -ErrorAction SilentlyContinue | Remove-Item -Recurse
}
if ($Shipping -and $UrlFirst) { $a = @($Url, "-windowed", "-ResX=$ResX", "-ResY=$ResY", "-nosplash") }
elseif ($Shipping) { $a = @("-SFAutoMatch=`"$Url`"", "-windowed", "-ResX=$ResX", "-ResY=$ResY", "-nosplash") }
# Lot 25: -AutoMatch, a development package started as a Shipping build is (the address through -SFAutoMatch, the game
# opens on the main menu first), with its log, to compare the two ways of starting
elseif ($AutoMatch) { $a = @("-SFAutoMatch=`"$Url`"", "-windowed", "-ResX=$ResX", "-ResY=$ResY", "-nosplash", "-ABSLOG=$W\$Tag.log", "-DPCVars=r.Shadow.Virtual.AllowScreenOverflowMessages=0") }
# Lot 24, cycle 20: the development package prints the overflows of the virtual shadow maps in yellow at the top of the
# screen ("[VSM] Non-Nanite Marking Job Queue overflow", 2 to 5 % of the pictures of three review matches of rev12), and
# the demo films are taken from it. The message off on screen only, the overflow is still written in the log
else { $a = @($Url, "-windowed", "-ResX=$ResX", "-ResY=$ResY", "-nosplash", "-ABSLOG=$W\$Tag.log", "-DPCVars=r.Shadow.Virtual.AllowScreenOverflowMessages=0") }
if ($Extra) { $a += $Extra.Split(" ", [System.StringSplitOptions]::RemoveEmptyEntries) }
$t0 = Get-Date
$proc = Start-Process -FilePath $exe.FullName -ArgumentList $a -PassThru
$csv = "$W\${Tag}_memory.csv"
"seconds,working_set_mb,private_mb" | Set-Content $csv -Encoding ascii
$first = -1; $peak = 0; $last = 0
while (-not $proc.WaitForExit(5000)) {
  $s = ((Get-Date) - $t0).TotalSeconds
  # the game itself is the child of the small launcher at the root of the package
  $game = Get-Process -Name "StrikeForce*" -ErrorAction SilentlyContinue | Sort-Object WorkingSet64 -Descending | Select-Object -First 1
  if ($game) {
    $ws = [math]::Round($game.WorkingSet64 / 1MB); $pm = [math]::Round($game.PrivateMemorySize64 / 1MB)
    "$([math]::Round($s)),$ws,$pm" | Add-Content $csv -Encoding ascii
    if ($s -gt 60 -and $first -lt 0) { $first = $pm }
    if ($pm -gt $peak) { $peak = $pm }
    $last = $pm
  }
  if ($s -gt $Timeout) { "TIMEOUT: stopping this game instance"; Get-Process -Name "StrikeForce*" -ErrorAction SilentlyContinue | Stop-Process -Force; break }
}
# the launcher may return before the game: wait for the game itself
while (Get-Process -Name "StrikeForce*" -ErrorAction SilentlyContinue) {
  Start-Sleep -Seconds 5
  $s = ((Get-Date) - $t0).TotalSeconds
  $game = Get-Process -Name "StrikeForce*" -ErrorAction SilentlyContinue | Sort-Object WorkingSet64 -Descending | Select-Object -First 1
  if ($game) {
    $ws = [math]::Round($game.WorkingSet64 / 1MB); $pm = [math]::Round($game.PrivateMemorySize64 / 1MB)
    "$([math]::Round($s)),$ws,$pm" | Add-Content $csv -Encoding ascii
    if ($s -gt 60 -and $first -lt 0) { $first = $pm }
    if ($pm -gt $peak) { $peak = $pm }
    $last = $pm
  }
  if ($s -gt $Timeout) { "TIMEOUT: stopping this game instance"; Get-Process -Name "StrikeForce*" -ErrorAction SilentlyContinue | Stop-Process -Force; break }
}
"package run ${Tag}: " + [math]::Round(((Get-Date) - $t0).TotalMinutes, 1) + " min, private memory after one minute $first MB, peak $peak MB, at the end $last MB"
# the journals, and the folder of screenshots of each match when the address asks for them (AutoShots over 0)
$files = @()
foreach ($saved in $roots) { $files += @(Get-ChildItem "$saved\AutoPlay" -Filter "$Tag*" -ErrorAction SilentlyContinue | Where-Object { -not ($FilmsStay -and $_.PSIsContainer) }) }
foreach ($f in $files) { Copy-Item $f.FullName "$W\$($f.Name)" -Recurse -Force }
if ($FilmsStay) {
  $films = "D:\StrikeForce_Storage\Work\$Lot\films"
  New-Item -ItemType Directory -Force $films | Out-Null
  foreach ($saved in $roots) {
    foreach ($d in @(Get-ChildItem "$saved\AutoPlay" -Filter "$Tag*" -Directory -ErrorAction SilentlyContinue)) {
      if (Test-Path "$films\$($d.Name)") { Remove-Item "$films\$($d.Name)" -Recurse -Force }
      Move-Item $d.FullName "$films\$($d.Name)"
      "film moved: $films\$($d.Name), " + @(Get-ChildItem "$films\$($d.Name)" -File).Count + " frames"
    }
  }
}
"journals copied: " + $files.Count + " (" + (($files | ForEach-Object { $_.Directory.FullName + "\" + $_.Name }) -join ", ") + ")"
# settings and saves written by the run go aside, those of before come back
foreach ($m in $mine) {
  $i = $m[0]; $f = $m[1]; $name = Split-Path $f -Leaf
  if (Test-Path $f) { Move-Item $f "$left\$i\$name" -Force }
  if (Test-Path "$kept\$i\$name") { Copy-Item "$kept\$i\$name" $f -Force }
}
# a saved folder of the user that the run created is moved aside whole (nothing of the user was in it)
if ($Shipping -and -not $userRootExisted -and (Test-Path $userRoot)) {
  Move-Item $userRoot "$left\user_saved" -Force
  "the saved folder the run created in $userRoot was moved to $left\user_saved"
  if (-not (Get-ChildItem "$env:LOCALAPPDATA\StrikeForce" -Force -ErrorAction SilentlyContinue)) { Remove-Item "$env:LOCALAPPDATA\StrikeForce" -ErrorAction SilentlyContinue }
}
if (Test-Path "$W\$Tag.log") { Get-Content "$W\$Tag.log" | Select-String -Pattern "Fatal error|Assertion failed|Ensure condition failed|Error: Couldn't find file|LogStreaming: Error|invalid ShaderMap|Default Material will" | Select-Object -First 12 | ForEach-Object { $_.Line.Substring(0, [Math]::Min(240, $_.Line.Length)) } }
