param([string]$Map = "L_Varnovo", [string]$Mode = "TDM", [string]$Class = "Assault", [int]$Primary = -1, [string]$Tag = "film",
      [int]$Time = 4, [int]$Score = 30, [int]$Bots = 9, [string]$PlayerProfile = "good", [int]$Level = 8, [switch]$NoHUD, [switch]$Stills,
      [double]$StillEvery = 0.5, [double]$Tour = 0, [int]$Timeout = 2400, [string]$Lot = "Lot24", [double]$Every = 0.01, [string]$Out = "")
# Lot 24: films a match of the packaged game (Development) for the demo media, frame by frame, with its sound.
#   The game runs at a fixed time step of 1/60 s (-UseFixedTimeStep -FPS=60), however slowly the frames are drawn, and the
#   automatic player takes a screenshot at every frame as JPEG (?AutoShots=0.01?AutoJpg). -DeterministicAudio replaces the
#   sound card by the non real time audio device of the engine: the sound of every frame is rendered for the game time of
#   that frame, and recorded (?AutoAudio), so it stays in step with the frames. -RenderOffScreen draws the game without a
#   window, and -ForceRes keeps it at 1920 x 1080 whatever the desktop is (a screen switched off leaves Windows a desktop
#   of 1024 x 768, and the engine shrinks a window to the desktop: 4:3 frames, or 888 x 500 off screen). A game without
#   the focus is silent, the recording too: UnfocusedVolumeMultiplier=1.0.
#   The frames go to D:\StrikeForce_Storage\Work\<Lot>\films\<Tag>, the journal and the sound to Saved/<Lot>/package.
#   Then: python Tools/Tests/make_media.py clips <Tag> (or cut, align, frames).
#   -Stills: no film but a PNG every $StillEvery s without the HUD (?AutoNoHUD), for the still images.
#   -Tour <s>: no film but the tour of the review cameras of the level, <s> seconds on each, a PNG without the HUD at
#   each (?AutoTour), round after round from 20 s into the match.
#   -Primary: the primary weapon among the options of the class (Assault 1: MLR-46, Scout 1: PA-12 since Lot 25, 2 before it), -1 the default one.
#   -Level: the level of progression of the player for the match (all weapons are unlocked at 8).
#   -Every <s>: a frame every <s> seconds of game time instead of every frame (0.05: one frame in three, a third of the
#   disk, for the films that check a change rather than make the media; the frames are numbered one after the other).
#   -Out <folder> (Lot 25): the Development package to film, default the one of run_package.ps1 on the storage disk.
$P = "C:\Dev\Projects\StrikeForce"
# every variable in braces: PowerShell would read "$Score?Time" as one variable named "Score?Time"
$url = "/Game/Maps/${Map}?QuickMatch?Score=${Score}?Time=${Time}?Mode=${Mode}?Bots=${Bots}?Difficulty=Normal?Class=${Class}?AutoPlay?AutoTag=${Tag}?AutoQuit?AutoProfile=${PlayerProfile}?AutoLevel=${Level}"
if ($Primary -ge 0) { $url += "?Primary=${Primary}" }
if ($Tour -gt 0) { $url += "?AutoShots=0?AutoNoHUD?AutoTour=${Tour}" }
elseif ($Stills) { $url += "?AutoShots=${StillEvery}?AutoNoHUD" } else { $url += "?AutoShots=${Every}?AutoJpg?AutoAudio" }
if ($NoHUD -and -not $Stills) { $url += "?AutoNoHUD" }
"film ${Tag}: $url"
& "$P\Tools\Automation\run_package.ps1" -Url $url -Tag $Tag -Timeout $Timeout -MasterVolume 100 -FilmsStay -Lot $Lot -Out $Out `
  -Extra "-UseFixedTimeStep -FPS=60 -DeterministicAudio -RenderOffScreen -ForceRes -ini:Engine:[Audio]:UnfocusedVolumeMultiplier=1.0"
