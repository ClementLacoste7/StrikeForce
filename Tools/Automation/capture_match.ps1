param([string]$Url = "/Game/Maps/L_Varnovo?QuickMatch?Score=30?Time=4?Mode=TDM?Bots=9?Difficulty=Normal?Class=Assault?AutoPlay?AutoTag=cap?AutoShots=0?AutoQuit?AutoProfile=good?AutoAudio",
      [string]$Tag = "cap", [int]$Seconds = 330, [string]$Lot = "Lot24", [switch]$Shipping, [int]$Volume = 80, [string]$Extra = "")
# Lot 24: films a match of the packaged game played by the automatic player, for the demo videos.
#   REPLACED by Tools/Automation/film_match.ps1, which films inside the game: with the screen switched off or the session
#   locked, ddagrab gets no frame at all and waits forever, and Windows keeps a desktop of 1024 x 768. Kept for a session
#   with a screen on; Tools/Tests/make_media.py no longer reads its films.
#   The match runs through Tools/Automation/run_package.ps1 (in a job: it waits for the game and puts the package back as it
#   was), in a borderless window over the whole screen, sound at $Volume percent. As soon as the window of the game is up,
#   ffmpeg films the screen (ddagrab, Desktop Duplication, 1920 x 1080 at 60 frames per second, NVENC H.264 into Matroska,
#   which a stop at any moment leaves readable) until the game closes. The game records its own sound to
#   <tag>_audio.wav (?AutoAudio) and writes in its journal the wall clock of the start of that recording; the wall clock
#   of the start of the film is written to <tag>.start.txt. No sound device of the computer is recorded.
#   Output: D:\StrikeForce_Storage\Work\<Lot>\media_raw\<tag>.mkv, <tag>.start.txt, <tag>.ffmpeg.txt; the journal and the
#   sound come back with the package run in Saved/<Lot>/package.
$P = "C:\Dev\Projects\StrikeForce"
$raw = "D:\StrikeForce_Storage\Work\$Lot\media_raw"
$ff = "C:\Program Files\kdenlive\bin\ffmpeg.exe"
New-Item -ItemType Directory -Force $raw | Out-Null
if (Get-Process UnrealEditor, UnrealEditor-Cmd, blender, StrikeForce -ErrorAction SilentlyContinue) { "ANOTHER HEAVY INSTANCE IS RUNNING: not launched"; return }
$runArgs = @{ Url = $Url; Tag = $Tag; MasterVolume = $Volume; Lot = $Lot; Timeout = $Seconds + 240; Fullscreen = $true }
if ($Shipping) { $runArgs.Shipping = $true }
if ($Extra) { $runArgs.Extra = $Extra }
$job = Start-Job -ScriptBlock { param($P, $a) & "$P\Tools\Automation\run_package.ps1" @a } -ArgumentList $P, $runArgs
# the window of the game
$game = $null
$t = [Diagnostics.Stopwatch]::StartNew()
while ($t.Elapsed.TotalSeconds -lt 120 -and -not $game) {
  $game = Get-Process StrikeForce* -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
  if (-not $game) { Start-Sleep -Milliseconds 250 }
}
if (-not $game) { "NO GAME WINDOW"; Receive-Job $job -Wait; return }
# a moment for the window to cover the screen
Start-Sleep -Seconds 2
$start = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
$film = "$raw\$Tag.mkv"
$ffArgs = @("-hide_banner", "-y", "-f", "lavfi", "-i", "ddagrab=output_idx=0:framerate=60:draw_mouse=0", "-t", "$Seconds",
            "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "17", "-b:v", "0", "-g", "60", $film)
$capture = Start-Process -FilePath $ff -ArgumentList $ffArgs -PassThru -WindowStyle Hidden -RedirectStandardError "$raw\$Tag.ffmpeg.txt"
"$start" | Set-Content "$raw\$Tag.start.txt"
# the film stops with the game (the end of the match, AutoQuit)
while (-not $game.HasExited -and -not $capture.HasExited) { Start-Sleep -Milliseconds 200 }
if (-not $capture.HasExited) { Stop-Process -Id $capture.Id -Force -ErrorAction SilentlyContinue }
"film: $film, started $start, game closed after {0:N0} s" -f (([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - $start) / 1000.0)
Receive-Job $job -Wait
Remove-Job $job
