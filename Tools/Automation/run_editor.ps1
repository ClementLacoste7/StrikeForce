param([string]$Script, [string]$Log = "editor.log", [int]$Timeout = 2400, [string]$Env = "", [string]$Lot = "Lot24", [string]$Plugins = "")
# Runs a Python script in the full editor (one Unreal instance at a time). The user's GameUserSettings.ini is saved
# before the run and put back after it. Logs go to Saved/<Lot>/logs.
$P = "C:\Dev\Projects\StrikeForce"
$W = "$P\Saved\$Lot"
New-Item -ItemType Directory -Force "$W\logs", "$W\settings" | Out-Null
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1); "free RAM before launch: $free GB"
if (Get-Process UnrealEditor, UnrealEditor-Cmd, blender -ErrorAction SilentlyContinue) { "ANOTHER HEAVY INSTANCE IS RUNNING: not launched"; return }
$G = "$P\Saved\Config\WindowsEditor\GameUserSettings.ini"
Copy-Item $G "$W\settings\GameUserSettings.before_editor.ini" -Force
$env:SF_QUIT_EDITOR = "1"
# Lot 24: the variables given by -Env to an earlier launch of this same session must not reach this one (a Dockside built
# without its lower hull lights left SF_DOCK_LOOK behind, and the build that followed, meant to have them, had none)
if ($env:SF_EDITOR_ENV_KEYS) { foreach ($k in ($env:SF_EDITOR_ENV_KEYS -split ",")) { if ($k) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue } } }
$keys = @()
foreach ($kv in ($Env -split ";")) { if ($kv) { $k, $v = $kv -split "=", 2; Set-Item -Path "Env:$k" -Value $v; $keys += $k } }
$env:SF_EDITOR_ENV_KEYS = ($keys -join ",")
$a = @("`"$P\StrikeForce.uproject`"", ("-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,GeometryScripting" + $(if ($Plugins) { "," + $Plugins } else { "" })), "-ExecCmds=`"py $Script`"", '-unattended', '-nosplash', "-ABSLOG=$W\logs\$Log")
$t0 = Get-Date
$p = Start-Process -FilePath "C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $a -PassThru
if (-not $p.WaitForExit($Timeout * 1000)) { "TIMEOUT: stopping this editor instance"; Stop-Process -Id $p.Id -Force }
"exit " + $p.HasExited + " " + $p.ExitCode + " after " + [math]::Round(((Get-Date) - $t0).TotalMinutes, 1) + " min"
# Lot 24, cycle 34: the variables given by -Env are taken back once the editor is closed. Left in the session they reached
# the package runs a chain launched after the probe: the films film_towndom_o and film_dock_o played with SF_ARMS_AIMBASE=0
# set for the probe C34_adsfire_off before them, the fix off
foreach ($k in $keys) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
Remove-Item Env:SF_EDITOR_ENV_KEYS -ErrorAction SilentlyContinue
Copy-Item "$W\settings\GameUserSettings.before_editor.ini" $G -Force
