"""Gmail 常時通知システム — 常駐ポーリングスクリプト。

pythonw.exe gmail_notifier.py で起動するとコンソールなしで常駐する。
初回実行時は OAuth 同意のためブラウザが開くので、
最初の1回は `python gmail_notifier.py` を直接実行して認証を済ませること。
"""
import json
import logging
import logging.handlers
import re
import time

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

import auth
import state as state_module
from notifier import show_mail_notification
from paths import CONFIG_PATH, LOG_PATH, ensure_dirs

DEFAULT_CONFIG = {
    "polling_interval_seconds": 60,
    "important_only": False,
    "notification_sound": True,
}

MAX_BACKOFF_SECONDS = 30 * 60

log = logging.getLogger("gmail_notifier")


def setup_logging():
    ensure_dirs()
    handler = logging.handlers.RotatingFileHandler(
        LOG_PATH, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    root = logging.getLogger("gmail_notifier")
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    # コンソール実行時は標準出力にも出す(pythonw では stdout が無いので握りつぶす)
    try:
        console = logging.StreamHandler()
        console.setFormatter(handler.formatter)
        root.addHandler(console)
    except Exception:
        pass


def load_config() -> dict:
    config = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config.update(json.load(f))
    except FileNotFoundError:
        log.warning("config.json が見つかりません。デフォルト設定を使用します。")
    except json.JSONDecodeError:
        log.exception("config.json の解析に失敗しました。デフォルト設定を使用します。")
    return config


def parse_sender(from_header: str) -> str:
    if not from_header:
        return "(不明な送信者)"
    match = re.match(r'^\s*"?([^"<]*)"?\s*<[^>]+>\s*$', from_header)
    if match and match.group(1).strip():
        return match.group(1).strip()
    return from_header.strip()


def get_header(headers: list, name: str) -> str:
    for h in headers:
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


def fetch_current_history_id(service) -> str:
    profile = service.users().getProfile(userId="me").execute()
    return profile["historyId"]


def poll_once(service, cfg: dict, state: dict):
    start_history_id = state.get("last_history_id")
    if not start_history_id:
        state["last_history_id"] = fetch_current_history_id(service)
        state_module.save_state(state)
        log.info("初回起動: historyId=%s を基準として保存しました。", state["last_history_id"])
        return

    notified_ids = set(state["notified_message_ids"])
    new_messages = {}
    page_token = None

    while True:
        try:
            resp = (
                service.users()
                .history()
                .list(
                    userId="me",
                    startHistoryId=start_history_id,
                    historyTypes=["messageAdded"],
                    pageToken=page_token,
                )
                .execute()
            )
        except HttpError as e:
            if e.resp.status == 404:
                log.warning("historyId が古すぎます。現在のhistoryIdで基準をリセットします。")
                state["last_history_id"] = fetch_current_history_id(service)
                state_module.save_state(state)
                return
            raise

        for record in resp.get("history", []):
            for added in record.get("messagesAdded", []):
                msg = added.get("message", {})
                msg_id = msg.get("id")
                label_ids = set(msg.get("labelIds", []))
                if not msg_id or msg_id in notified_ids:
                    continue
                if "INBOX" not in label_ids:
                    continue
                if cfg["important_only"] and "IMPORTANT" not in label_ids:
                    continue
                new_messages[msg_id] = msg

        page_token = resp.get("nextPageToken")
        if not page_token:
            latest_history_id = resp.get("historyId", start_history_id)
            break

    for msg_id, msg in new_messages.items():
        try:
            full = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=msg_id,
                    format="metadata",
                    metadataHeaders=["From", "Subject"],
                )
                .execute()
            )
        except HttpError:
            log.exception("メッセージ取得に失敗しました: id=%s", msg_id)
            continue

        if "UNREAD" not in set(full.get("labelIds", [])):
            log.info("既読のため通知をスキップ: id=%s", msg_id)
            state_module.mark_notified(state, msg_id)
            continue

        headers = full.get("payload", {}).get("headers", [])
        sender = parse_sender(get_header(headers, "From"))
        subject = get_header(headers, "Subject") or "(件名なし)"
        snippet = full.get("snippet", "")

        show_mail_notification(
            sender, subject, snippet, msg_id, sound=cfg["notification_sound"]
        )
        log.info("通知表示: id=%s from=%s subject=%s", msg_id, sender, subject)

        state_module.mark_notified(state, msg_id)

    state["last_history_id"] = latest_history_id
    state_module.save_state(state)


def main():
    setup_logging()
    log.info("Gmail 常時通知システムを起動します。")

    cfg = load_config()
    interval = cfg["polling_interval_seconds"]
    backoff = interval

    try:
        creds = auth.get_credentials()
    except Exception:
        log.exception("認証に失敗しました。credentials.json の配置と初回認証を確認してください。")
        return

    service = build("gmail", "v1", credentials=creds)
    state = state_module.load_state()

    while True:
        try:
            if not creds.valid:
                creds = auth.get_credentials()
                service = build("gmail", "v1", credentials=creds)

            poll_once(service, cfg, state)
            backoff = interval

        except HttpError as e:
            status = getattr(e.resp, "status", None)
            if status in (403, 429):
                backoff = min(backoff * 2, MAX_BACKOFF_SECONDS)
                log.warning("APIクォータ超過の可能性。バックオフ間隔を%d秒に延長します。", backoff)
            else:
                log.exception("Gmail API エラーが発生しました。")

        except Exception:
            log.exception("予期せぬエラーが発生しました。次のサイクルで継続します。")

        time.sleep(backoff)


if __name__ == "__main__":
    main()
