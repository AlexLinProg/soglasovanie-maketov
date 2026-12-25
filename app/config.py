import os
import re
import secrets
from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def from_env():
    # .env читаю тут, а не в run.py, чтобы его видели и gunicorn, и команды flask
    load_dotenv(os.path.join(ROOT, ".env"))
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
        "STUDIO_NAME": os.environ.get("STUDIO_NAME", "Согласование макетов"),
        "STUDIO_LOGO": os.environ.get("STUDIO_LOGO", ""),
        "STUDIO_CONTACT": os.environ.get("STUDIO_CONTACT", ""),
        "ACCENT_COLOR": accent(os.environ.get("ACCENT_COLOR", "")),
        "TIMEZONE": zone(os.environ.get("TIMEZONE", "Europe/Moscow")),
        "BEHIND_PROXY": os.environ.get("BEHIND_PROXY") == "1",
    }


def zone(name):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        print(f"Не знаю часовой пояс {name}, показываю время по UTC")
        return timezone.utc


def accent(value):
    value = value.strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value
    return "#2f6fde"
