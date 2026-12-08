param([string]$Out = "D:\StrikeForce_Storage\Work\Lot21\audio\vo_raw", [string]$Voice = "Microsoft Hortense Desktop", [int]$Rate = 1)
# Strike Force - Lot 21: temporary lines of the announcer, spoken by the speech synthesizer of Windows (no recording, no
# download). One WAV per line of lot21_announcer_lines.json, 22 kHz mono, in $Out. Then:
#   python Tools/Audio/process_lot21_announcer.py <$Out> <folder of the prepared sounds>     radio voice, SW_SF_VO_<line>.wav
#   Tools/AssetSetup/setup_lot21_audio.py                                                     import in /Game/Audio/Announcer
# These voices stand in for a recorded announcer: replace them before any release.
Add-Type -AssemblyName System.Speech
New-Item -ItemType Directory -Force $Out | Out-Null
$lines = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot "lot21_announcer_lines.json") | ConvertFrom-Json
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speech.SelectVoice($Voice)
$speech.Rate = $Rate
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($line in $lines.PSObject.Properties) {
  $speech.SetOutputToWaveFile((Join-Path $Out ($line.Name + ".wav")), $format)
  $speech.Speak($line.Value)
  Write-Output ("{0,-22} {1}" -f $line.Name, $line.Value)
}
$speech.SetOutputToNull()
$speech.Dispose()
