import json
import logging
import os

from paths import STATE_PATH, ensure_dirs

MAX_NOTIFIED_IDS = 500

log = logging.getLogger("gmail_notifier.state")

_DEFAULT_STATE = {"last_history_id": None, "notified_message_ids": []}


def load_state() -> dict:
    if not os.path.exists(STATE_PATH):
        return dict(_DEFAULT_STATE)
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            "last_history_id": data.get("last_history_id"),
            "notified_message_ids": data.get("notified_message_ids", []),
        }
    except (json.JSONDecodeError, OSError):
        log.exception("状態ファイルの読み込みに失敗しました。初期状態から開始します。")
        return dict(_DEFAULT_STATE)


def save_state(state: dict):
    ensure_dirs()
    state["notified_message_ids"] = state["notified_message_ids"][-MAX_NOTIFIED_IDS:]
    tmp_path = STATE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, STATE_PATH)


def mark_notified(state: dict, message_id: str):
    state["notified_message_ids"].append(message_id)
