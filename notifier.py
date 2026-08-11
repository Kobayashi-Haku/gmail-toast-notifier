import logging

from win11toast import toast

log = logging.getLogger("gmail_notifier.notifier")

MAX_BODY_LEN = 40


def _truncate(text: str, limit: int = MAX_BODY_LEN) -> str:
    text = (text or "").replace("\n", " ").replace("\r", " ").strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "…"


def show_mail_notification(sender: str, subject: str, snippet: str, message_id: str, sound: bool = True):
    gmail_url = f"https://mail.google.com/mail/u/0/#inbox/{message_id}"
    body = _truncate(f"{subject}  {snippet}")
    try:
        toast(
            sender or "(不明な送信者)",
            body,
            on_click=gmail_url,
            audio=None if sound else {"silent": "true"},
            app_id="Gmail 通知",
        )
    except Exception:
        log.exception("トースト通知の表示に失敗しました: message_id=%s", message_id)
