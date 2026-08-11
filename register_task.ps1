# ログオン時に Gmail 通知常駐プロセスを自動起動するタスクを登録します。
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$scriptPath = Join-Path $scriptDir "gmail_notifier.py"
$taskName = "GmailNotifier"

$pythonwPath = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $pythonwPath) {
    $pythonPath = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
    if ($pythonPath) {
        $candidate = Join-Path (Split-Path $pythonPath) "pythonw.exe"
        if (Test-Path $candidate) { $pythonwPath = $candidate }
    }
}
if (-not $pythonwPath) {
    throw "pythonw.exe が見つかりません。Pythonのインストール状況を確認してください。"
}

$argument = '"' + $scriptPath + '"'
$action = New-ScheduledTaskAction -Execute $pythonwPath -Argument $argument -WorkingDirectory $scriptDir
$trigger = New-ScheduledTaskTrigger -AtLogOn

$settingsParams = @{
    AllowStartIfOnBatteries    = $true
    DontStopIfGoingOnBatteries = $true
    MultipleInstances          = "IgnoreNew"
    StartWhenAvailable         = $true
}
$settings = New-ScheduledTaskSettingsSet @settingsParams

$registerParams = @{
    TaskName    = $taskName
    Action      = $action
    Trigger     = $trigger
    Settings    = $settings
    Description = "Gmail 常時通知システム(常駐プロセス)"
    Force       = $true
}
Register-ScheduledTask @registerParams | Out-Null

Write-Output "タスク '$taskName' を登録しました。次回ログオン時から自動起動します。"
Write-Output "すぐに試す場合: Start-ScheduledTask -TaskName '$taskName'"
