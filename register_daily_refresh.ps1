$ErrorActionPreference = 'Stop'
if (-not $env:CONDA_PREFIX -or -not $env:CONDA_EXE) { throw 'Run from Anaconda Prompt after conda activate finance.' }
$root = $PSScriptRoot
$arguments = 'run --no-capture-output -p "' + $env:CONDA_PREFIX + '" python "' + (Join-Path $root 'refresh_data.py') + '"'
$action = New-ScheduledTaskAction -Execute $env:CONDA_EXE -Argument $arguments -WorkingDirectory $root
$triggers = @(New-ScheduledTaskTrigger -Daily -At '4:35 PM'; New-ScheduledTaskTrigger -Daily -At '8:00 PM')
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 45)
Register-ScheduledTask -TaskName 'LGCSI Daily Refresh' -Action $action -Trigger $triggers -Principal $principal -Settings $settings -Force | Out-Null
Get-ScheduledTask -TaskName 'LGCSI Daily Refresh' | Select-Object TaskName,State
