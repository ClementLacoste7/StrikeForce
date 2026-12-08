param([string]$Script, [string]$Log = "commandlet.log", [int]$Timeout = 600, [string]$Env = "", [string]$Lot = "Lot24", [string]$Plugins = "")
# Runs a Python script in the editor commandlet (no rendering, no editor subsystems). One heavy instance at a time.
# A commandlet that finished its script but does not exit is stopped at the timeout (only the instance started here).
$P = "C:\Dev\Projects\StrikeForce"
$W = "$P\Saved\$Lot"
New-Item -ItemType Directory -Force "$W\logs" | Out-Null
$free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1); "free RAM before launch: $free GB"
if (Get-Process UnrealEditor, UnrealEditor-Cmd, blender -ErrorAction SilentlyContinue) { "ANOTHER HEAVY INSTANCE IS RUNNING: not launched"; return }
$keys = @()
foreach ($kv in ($Env -split ";")) { if ($kv) { $k, $v = $kv -split "=", 2; Set-Item -Path "Env:$k" -Value $v; $keys += $k } }
$a = @("`"$P\StrikeForce.uproject`"", '-run=pythonscript', "-script=`"$Script`"", ("-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,GeometryScripting" + $(if ($Plugins) { "," + $Plugins } else { "" })), '-unattended', '-nullrhi', '-nosplash', "-ABSLOG=$W\logs\$Log")
$t0 = Get-Date
$p = Start-Process -FilePath "C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" -ArgumentList $a -PassThru -WindowStyle Hidden
if (-not $p.WaitForExit($Timeout * 1000)) { "TIMEOUT: stopping this commandlet"; Stop-Process -Id $p.Id -Force }
"exit " + $p.HasExited + " " + $p.ExitCode + " after " + [math]::Round(((Get-Date) - $t0).TotalMinutes, 1) + " min"
# Lot 24, cycle 34: the variables given by -Env are taken back once the commandlet is done. Left in the session they reached
# the package runs a chain launched after the probe: the films film_towndom_o and film_dock_o played with SF_ARMS_AIMBASE=0
# set for the probe C34_adsfire_off before them, the fix off
foreach ($k in $keys) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
