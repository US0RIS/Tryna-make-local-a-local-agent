# Optional: run on the deployment laptop, after the app has been installed and tested.
# The app starts at this user's next Windows logon, not before logon.
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$python=Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'Run start.cmd successfully first.' }
$action=New-ScheduledTaskAction -Execute $python -Argument ('"'+(Join-Path $root 'run.py')+'" --no-browser') -WorkingDirectory $root
$trigger=New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName 'AutonomyLab' -Action $action -Trigger $trigger -Settings $settings -Description 'Local autonomous agent runtime' -Force
