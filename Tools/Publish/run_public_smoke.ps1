param([string]$Project = "", [string]$Mode = "game", [string]$Map = "/Game/Maps/L_PublicDemo", [string]$Tag = "smoke",
      [string]$OutDir = "", [int]$Timeout = 600, [string]$Env = "", [int]$ResX = 1600, [int]$ResY = 900)
# Opens a copy of the project (the public repository by default, the folder two levels above this script) once, in the
# editor (-Mode editor, Tools/Publish/public_editor_check.py) or in game on a map (-Mode game, Tools/Publish/public_smoke.py),
# waits for it to quit and gathers the result: probe_<Tag>.json, the log <Tag>.log and the screenshots renamed after the
# names the probe gave them, in OutDir (default Saved/Smoke of the project). One Unreal instance at a time.
#   -Env "K=V;K2=V2"   variables for this launch only (SF_SMOKE_MATCH=1 plays a quick match after the menu)
$Root = if ($Project) { Split-Path -Parent $Project } else { (Resolve-Path "$PSScriptRoot\..\..").Path }
if (-not $Project) { $Project = Join-Path $Root "StrikeForce.uproject" }
if (-not $OutDir) { $OutDir = Join-Path $Root "Saved\Smoke" }
New-Item -ItemType Directory -Force $OutDir | Out-Null
if (Get-Process UnrealEditor, UnrealEditor-Cmd -ErrorAction SilentlyContinue) { "ANOTHER UNREAL INSTANCE IS RUNNING: not launched"; return }
$Editor = "C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe"
$keys = @()
foreach ($kv in ($Env -split ";")) { if ($kv) { $k, $v = $kv -split "=", 2; Set-Item -Path "Env:$k" -Value $v; $keys += $k } }
$env:SF_PROBE_DIR = $OutDir
$env:SF_PROBE_TAG = $Tag
$env:SF_QUIT_EDITOR = "1"
$Shots = Join-Path $Root "Saved\Screenshots\WindowsEditor"
Get-ChildItem $Shots -Filter "*.png" -ErrorAction SilentlyContinue | Remove-Item
$Script = ((Join-Path $Root "Tools\Publish\$(if ($Mode -eq 'editor') { 'public_editor_check.py' } else { 'public_smoke.py' })") -replace "\\", "/")
if ($Mode -eq "editor") {
  $a = @("`"$Project`"", "-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities", "-ExecCmds=`"py $Script`"", "-unattended", "-nosplash", "-ABSLOG=`"$OutDir\$Tag.log`"")
} else {
  $a = @("`"$Project`"", $Map, "-game", "-windowed", "-ResX=$ResX", "-ResY=$ResY", "-ForceRes", "-EnablePlugins=PythonScriptPlugin", "-ExecCmds=`"py $Script`"",
         "`"-ini:Engine:[Audio]:UnfocusedVolumeMultiplier=0.0`"", "-nosplash", "-ABSLOG=`"$OutDir\$Tag.log`"")
}
$t0 = Get-Date
$p = Start-Process -FilePath $Editor -ArgumentList $a -PassThru
if (-not $p.WaitForExit($Timeout * 1000)) { "TIMEOUT: stopping this instance"; Stop-Process -Id $p.Id -Force }
"exit " + $p.HasExited + " " + $p.ExitCode + " after " + [math]::Round(((Get-Date) - $t0).TotalMinutes, 1) + " min"
foreach ($k in $keys + @("SF_PROBE_DIR", "SF_PROBE_TAG", "SF_QUIT_EDITOR")) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
$json = Join-Path $OutDir "probe_$Tag.json"
if (-not (Test-Path $json)) { "NO RESULT FILE $json"; return }
$j = Get-Content $json -Raw -Encoding utf8 | ConvertFrom-Json
$files = @(Get-ChildItem $Shots -Filter "ScreenShot*.png" -ErrorAction SilentlyContinue | Sort-Object Name)
if ($files.Count) { New-Item -ItemType Directory -Force "$OutDir\shots_$Tag" | Out-Null }
for ($i = 0; $i -lt $files.Count; $i++) { $n = if ($i -lt @($j.shots).Count) { $j.shots[$i] } else { "extra_$i" }; Move-Item $files[$i].FullName "$OutDir\shots_$Tag\$n.png" -Force }
"screenshots " + $files.Count
$j.errors
$j.measures.missing_packs | ForEach-Object { "missing: " + $_ }
$j.checks | ForEach-Object { ($(if ($_.ok) { "PASS" } else { "FAIL" })) + " " + $_.name + " | " + $_.detail.Substring(0, [Math]::Min(300, $_.detail.Length)) }
Select-String -Path "$OutDir\$Tag.log" -Pattern "Fatal error|Assertion failed|Unhandled Exception|=== Critical error" | Select-Object -First 5 | ForEach-Object { "CRASH LINE: " + $_.Line }
