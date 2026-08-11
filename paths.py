import os

APP_DIR = os.path.join(os.environ["APPDATA"], "gmail_notifier")
LOG_DIR = os.path.join(APP_DIR, "logs")

TOKEN_PATH = os.path.join(APP_DIR, "token.json")
STATE_PATH = os.path.join(APP_DIR, "state.json")
LOG_PATH = os.path.join(LOG_DIR, "app.log")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_PATH = os.path.join(SCRIPT_DIR, "credentials.json")
CONFIG_PATH = os.path.join(SCRIPT_DIR, "config.json")


def ensure_dirs():
    os.makedirs(LOG_DIR, exist_ok=True)
