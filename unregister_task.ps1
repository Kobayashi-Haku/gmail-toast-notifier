# 登録した自動起動タスクを削除します。
$taskName = "GmailNotifier"

if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Output "タスク '$taskName' を削除しました。"
} else {
    Write-Output "タスク '$taskName' は登録されていません。"
}
