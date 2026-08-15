import logging
import os

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from paths import CREDENTIALS_PATH, TOKEN_PATH, ensure_dirs

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

log = logging.getLogger("gmail_notifier.auth")


def get_credentials() -> Credentials:
    ensure_dirs()
    creds = None

    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_token(creds)
            return creds
        except RefreshError:
            log.exception("リフレッシュトークンが無効です。再認証が必要です。")
            creds = None
        except Exception:
            # ネットワーク未接続などの一時的なエラー。トークンはまだ無効と
            # 確定していないため、ブラウザでの再認証はせず呼び出し元にリトライさせる。
            log.warning("トークンのリフレッシュに失敗しました(一時的なエラーの可能性)。後で再試行します。")
            raise

    if not os.path.exists(CREDENTIALS_PATH):
        raise FileNotFoundError(
            f"credentials.json が見つかりません: {CREDENTIALS_PATH}\n"
            "Google Cloud Console で OAuth クライアント(デスクトップアプリ)を作成し、"
            "credentials.json としてこのフォルダに配置してください。"
        )

    flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
    creds = flow.run_local_server(port=0)
    _save_token(creds)
    return creds


def _save_token(creds: Credentials):
    ensure_dirs()
    with open(TOKEN_PATH, "w", encoding="utf-8") as f:
        f.write(creds.to_json())
