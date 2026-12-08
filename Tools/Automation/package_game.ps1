param([string]$Config = "Development", [string]$Out = "D:\StrikeForce_Storage\Work\Lot24\package", [int]$Parallel = 4, [switch]$Iterate, [string]$Lot = "Lot24")
# Builds, cooks and packages the game for Windows (no editor needed to run it). The cook is an Unreal process: nothing
# else of Unreal may run meanwhile. The package is staged straight into $Out\Windows (StrikeForce.exe), on the storage
# disk, with no second copy; the cooked content stays in Saved/Cooked of the project. The log goes to Saved/<Lot>/logs.
#   -Config Development|Shipping   -Iterate: cook only what changed since the last cook
# What is cooked: the maps and folders of [/Script/UnrealEd.ProjectPackagingSettings] in Config/DefaultGame.ini.
$P = "C:\Dev\Projects\StrikeForce"
$W = "$P\Saved\$Lot"
New-Item -ItemType Directory -Force "$W\logs", $Out | Out-Null
if (Get-Process UnrealEditor, UnrealEditor-Cmd, blender -ErrorAction SilentlyContinue) { "ANOTHER HEAVY INSTANCE IS RUNNING: not launched"; return }
$free = [math]::Round((Get-PSDrive C).Free / 1GB, 1); "free on C before the package: $free GB"
$uat = "C:\Program Files\Epic Games\UE_5.6\Engine\Build\BatchFiles\RunUAT.bat"
$a = @("BuildCookRun", "-project=`"$P\StrikeForce.uproject`"", "-noP4", "-platform=Win64", "-clientconfig=$Config", "-build", "-cook", "-stage", "-pak",
       "-stagingdirectory=`"$Out`"", "-unattended", "-utf8output", "-nocompileeditor", "-nodebuginfo", "-MaxParallelActions=$Parallel")
if ($Iterate) { $a += "-iterate" }
# Lot 25: the Shipping package is the one given to players, it carries the Visual C++ runtime installer of the engine
# (Engine\Extras\Redist\en-us\vc_redist.x64.exe), which the launcher of the game offers when the runtime is missing
if ($Config -eq "Shipping") { $a += "-prereqs" }
$t0 = Get-Date
& $uat @a *> "$W\logs\package_$Config.log"
$code = $LASTEXITCODE
$minutes = [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
"package $Config exit $code after $minutes min"
Get-Content "$W\logs\package_$Config.log" | Select-String -Pattern "BUILD SUCCESSFUL|BUILD FAILED|ERROR:|Error:|AutomationTool exiting" | Select-Object -Last 12 | ForEach-Object { $_.Line.Substring(0, [Math]::Min(260, $_.Line.Length)) }
$exe = Get-ChildItem "$Out" -Recurse -Filter "StrikeForce.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($exe) { "package: " + $exe.FullName; "size: " + [math]::Round(((Get-ChildItem $exe.Directory.FullName -Recurse | Measure-Object Length -Sum).Sum / 1GB), 2) + " GB" }
$free = [math]::Round((Get-PSDrive C).Free / 1GB, 1); "free on C after the package: $free GB"
