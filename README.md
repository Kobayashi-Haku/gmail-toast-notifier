# Gmail Toast Notifier

ブラウザでGmailタブを開いていなくても、新着メール(未読)をWindowsのトースト通知として常時受け取るための常駐スクリプトです。

- Gmail API の `history.list` による差分ポーリング(軽量・低クォータ)
- 既読になったメールは通知しない(直前に最新の `UNREAD` ラベルを確認)
- 通知クリックで該当メールをブラウザ(Gmail)で開く
- Windowsタスクスケジューラでログオン時に自動起動
- 通知済みメールの重複通知防止

## 動作環境

- Windows 10/11
- Python 3.11+
- 個人のGoogleアカウント(Gmail)

## セットアップ手順

### 1. リポジトリを取得して依存パッケージをインストール

```powershell
git clone https://github.com/Kobayashi-Haku/gmail-toast-notifier.git
cd gmail-toast-notifier
pip install -r requirements.txt
```

### 2. Google Cloud Console で OAuth クライアントを作成

1. [Google Cloud Console](https://console.cloud.google.com/) で新規プロジェクトを作成(または既存のものを選択)
2. 「APIとサービス」→「有効なAPIとサービス」で **Gmail API** を有効化
3. 「OAuth同意画面」(Google Auth Platform)を設定
   - ユーザーの種類は個人のGoogleアカウントなら **External** のみ選択可能
   - 「対象(Audience)」ページの「テストユーザー」に自分のGmailアドレスを追加
     (これを忘れると `access_denied` エラーになります)
4. 「認証情報」→「認証情報を作成」→「OAuthクライアントID」→ アプリケーションの種類は **デスクトップアプリ** を選択
5. 作成後、JSONをダウンロードして `credentials.json` という名前でこのリポジトリのルートに保存する

`credentials.json` は個人の認証情報のため、絶対にリポジトリにコミットしないでください(`.gitignore` 済み)。

### 3. 初回認証

コンソール付きで一度直接実行し、ブラウザでOAuth同意画面を完了させます。

```powershell
python gmail_notifier.py
```

ブラウザが開くのでGoogleアカウントでログインし、権限(メール読み取り専用)を許可してください。
成功すると `%APPDATA%\gmail_notifier\token.json` にトークンが保存され、以後は自動更新されます。
コンソールに新着メールの通知ログが出ることを確認したら `Ctrl+C` で一旦停止して構いません。

### 4. PC起動時の自動起動(タスクスケジューラ)

```powershell
powershell -ExecutionPolicy Bypass -File .\register_task.ps1
```

これで、ログオン時に `pythonw.exe gmail_notifier.py`(コンソール非表示)がバックグラウンドで自動起動します。

登録解除:

```powershell
powershell -ExecutionPolicy Bypass -File .\unregister_task.ps1
```

タスクの手動起動・停止・確認は以下でも可能です。

```powershell
Start-ScheduledTask -TaskName GmailNotifier
Stop-ScheduledTask -TaskName GmailNotifier
Get-ScheduledTask -TaskName GmailNotifier
```

## 設定 (`config.json`)

```json
{
  "polling_interval_seconds": 60,
  "important_only": false,
  "notification_sound": true
}
```

| キー | 説明 |
|------|------|
| `polling_interval_seconds` | ポーリング間隔(秒) |
| `important_only` | `true` にするとGmailが「重要」と判定したメールのみ通知 |
| `notification_sound` | 通知音の有無 |

設定変更後は常駐プロセスの再起動が必要です(`Stop-ScheduledTask` → `Start-ScheduledTask`、または一度ログオフ/ログオンし直す)。

## 動作の仕組み

1. `users.history.list` で `historyId` を使った差分取得を行い、`messages.list` の全件取得より軽量にAPIを呼び出す
2. `INBOX` ラベルが付いた新着メールのみを対象とし、送信済み・下書きは除外
3. 通知直前に取得した最新の状態で `UNREAD` ラベルが無い(=既に他端末などで既読済み)メールは通知しない
4. 通知済みのメッセージIDは `%APPDATA%\gmail_notifier\state.json` に保存し、再通知を防止(直近500件を保持)
5. 通知をクリックすると、既定のブラウザでそのメールがGmail上で開く
6. ログは `%APPDATA%\gmail_notifier\logs\app.log` にローテーション付きで出力
7. ネットワークエラーやAPIクォータ超過時は自動リトライ(クォータ超過時は指数バックオフ)し、プロセスは停止しない

## ディレクトリ構成

```
gmail-toast-notifier\
├── gmail_notifier.py    # メインスクリプト(常駐ループ)
├── auth.py              # OAuth認証処理
├── notifier.py          # トースト通知表示
├── state.py             # 状態管理(historyId, 通知済みID)
├── paths.py             # 各種ファイルパスの定義
├── config.json           # ポーリング間隔・フィルタ設定
├── credentials.json      # Google Cloud OAuthクライアント情報(要手動配置・Git管理外)
├── register_task.ps1     # タスクスケジューラ登録スクリプト
├── unregister_task.ps1   # タスクスケジューラ登録解除スクリプト
├── requirements.txt
└── README.md
```

## 既知の制約

- 単一Gmailアカウントのみ対応(複数アカウント対応は未実装)
- ポーリング間隔は `config.json` の手動編集で変更(設定UIなし)
- 通知クリック時に開くブラウザは既定のブラウザ固定
- Gmail Push通知(Cloud Pub/Sub)によるリアルタイム化は未実装(ポーリング方式)

## トラブルシューティング

- **`register_task.ps1` 実行時に構文エラーが出る**: PowerShell 5.1は非BOMの`.ps1`ファイル内の非ASCII文字(日本語コメントなど)をシステムの既定コードページとして誤読することがあります。このリポジトリのスクリプトはUTF-8 BOM付きで保存済みです。
- **`Register-ScheduledTask : アクセスが拒否されました`**: PowerShellを管理者として実行してから再度スクリプトを実行してください。
- **`access_denied` (エラー403) がGoogleログイン時に出る**: OAuth同意画面の「テストユーザー」に自分のGmailアドレスを追加していない可能性があります。

## ライセンス

[MIT License](LICENSE)
