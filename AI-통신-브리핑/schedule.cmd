@echo off
setlocal
set "BRIEF_FOLDER=%~dp0."
set "BRIEF_MODE=%~1"
set "BRIEF_TIME=%~2"
if not defined BRIEF_TIME set "BRIEF_TIME=08:00"
if /i "%BRIEF_MODE%"=="remove" goto remove
if /i "%BRIEF_MODE%"=="install" goto setup
if /i "%BRIEF_MODE%"=="preview" goto setup
echo Usage: schedule.cmd preview ^| install [HH:mm] ^| remove
exit /b 2
:setup
powershell.exe -NoProfile -NonInteractive -Command ^
 "$ErrorActionPreference = 'Stop';" ^
 "$folder = (Resolve-Path -LiteralPath $env:BRIEF_FOLDER).Path;" ^
 "if (-not (Test-Path -LiteralPath (Join-Path $folder 'digest.py'))) {throw 'Missing digest.py'};" ^
 "$run = '--distribution Ubuntu-22.04 --cd ' + [char]34 + $folder + [char]34 + ' --exec /usr/bin/python3 -B digest.py';" ^
 "$action = New-ScheduledTaskAction -Execute (Join-Path $env:WINDIR 'System32\wsl.exe') -Argument $run;" ^
 "$trigger = New-ScheduledTaskTrigger -Daily -At ([datetime]::ParseExact($env:BRIEF_TIME,'HH:mm',$null));" ^
 "$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10);" ^
 "$principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited;" ^
 "$task = New-ScheduledTask -Action $action -Trigger $trigger -Settings $settings -Principal $principal;" ^
 "if ($env:BRIEF_MODE -eq 'preview') { $task.Actions.Arguments; $task.Triggers.StartBoundary; exit 0 };" ^
 "Register-ScheduledTask -TaskName 'AI-Telecom-ResearchDigest' -InputObject $task"
exit /b %errorlevel%
:remove
schtasks.exe /Delete /TN "AI-Telecom-ResearchDigest" /F
exit /b %errorlevel%
