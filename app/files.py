import hashlib
import os
import secrets

from flask import current_app

ALLOWED = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
}


def looks_like(data, mime):
    """Проверка по первым байтам, чтобы под видом pdf не загрузили что-то другое."""
    if mime == "application/pdf":
        return data.startswith(b"%PDF-")
    if mime == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if mime == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if mime == "image/webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def extension(filename):
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()


def upload_dir(order_id):
    path = os.path.join(current_app.config["DATA_DIR"], "uploads", str(order_id))
    os.makedirs(path, exist_ok=True)
    return path


def save_upload(order_id, num, file):
    """Сохраняет файл на диск, возвращает данные для таблицы versions или None."""
    ext = extension(file.filename or "")
    if ext not in ALLOWED:
        return None
    data = file.read()
    if not looks_like(data, ALLOWED[ext]):
        return None
    return store_bytes(order_id, num, file.filename, data)


def store_bytes(order_id, num, filename, data):
    ext = extension(filename)
    stored = f"{num}-{secrets.token_hex(6)}.{ext}"
    with open(os.path.join(upload_dir(order_id), stored), "wb") as f:
        f.write(data)
    return {
        "filename": filename,
        "stored": stored,
        "mime": ALLOWED[ext],
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def stored_path(order_id, stored):
    return os.path.join(upload_dir(order_id), stored)
