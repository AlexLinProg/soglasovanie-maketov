import os
import secrets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def from_env():
    data_dir = os.environ.get("DATA_DIR") or os.path.join(ROOT, "data")
    secret = os.environ.get("SECRET_KEY")
    if not secret:
        # без ключа сессии сбросятся при перезапуске, но работать будет
        print("SECRET_KEY не задан, беру случайный")
        secret = secrets.token_hex(32)
    return {
        "SECRET_KEY": secret,
        "MANAGER_PASSWORD": os.environ.get("MANAGER_PASSWORD", ""),
        "DATA_DIR": data_dir,
        "DATABASE": os.path.join(data_dir, "app.db"),
        "MAX_CONTENT_LENGTH": int(os.environ.get("MAX_UPLOAD_MB", "50")) * 1024 * 1024,
    }
