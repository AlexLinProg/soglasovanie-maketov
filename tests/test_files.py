import hashlib
import sqlite3

import pytest

from app.config import accent, zone
from app.demo import make_pdf
from app.files import looks_like
from conftest import PDF, PNG


@pytest.mark.parametrize("data, mime, ok", [
    (PDF, "application/pdf", True),
    (b"MZ\x90\x00", "application/pdf", False),
    (PNG, "image/png", True),
    (PDF, "image/png", False),
    (b"\xff\xd8\xff\xe0", "image/jpeg", True),
    (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp", True),
    (b"RIFF\x00\x00\x00\x00WAVE", "image/webp", False),
    (PDF, "text/html", False),
])
def test_looks_like(data, mime, ok):
    assert looks_like(data, mime) is ok


def test_fake_pdf_rejected(manager):
    order_id = manager.create_order()
    r = manager.upload(order_id, b"MZ fake", "virus.pdf")
    assert "Такой файл не подойдёт" in r.get_data(as_text=True)
    assert "virus.pdf" not in manager.page(order_id)


def test_wrong_extension_rejected(manager):
    order_id = manager.create_order()
    r = manager.upload(order_id, PDF, "maket.html")
    assert "Такой файл не подойдёт" in r.get_data(as_text=True)


def test_png_accepted(manager):
    order_id = manager.create_order()
    assert "Версия 1 загружена" in manager.upload(order_id, PNG, "maket.png").get_data(as_text=True)


def test_sha256_saved(app, manager, order):
    db = sqlite3.connect(app.config["DATABASE"])
    saved = db.execute("SELECT sha256, size FROM versions").fetchone()
    assert saved == (hashlib.sha256(PDF).hexdigest(), len(PDF))


def test_too_big_file(app, manager):
    order_id = manager.create_order()
    app.config["MAX_CONTENT_LENGTH"] = 1024
    r = manager.upload(order_id, PDF + b"x" * 5000, "big.pdf")
    assert r.status_code == 413
    assert "Файл слишком большой" in r.get_data(as_text=True)


def test_nosniff(customer):
    r = customer.c.get(f"/m/{customer.token}/file/1")
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_logo(app, tmp_path, customer):
    assert customer.c.get("/brand/logo").status_code == 404
    logo = tmp_path / "logo.png"
    logo.write_bytes(PNG)
    app.config.update(STUDIO_LOGO=str(logo), STUDIO_NAME="Типография Тест")
    assert customer.c.get("/brand/logo").status_code == 200
    page = customer.page()
    assert "Типография Тест" in page and "/brand/logo" in page


def test_logo_only_pictures(app, customer):
    app.config["STUDIO_LOGO"] = "/etc/passwd"
    assert customer.c.get("/brand/logo").status_code == 404


def test_env_file_is_read(monkeypatch):
    import app.config as config
    seen = []
    monkeypatch.setattr(config, "load_dotenv", seen.append)
    config.from_env()
    assert seen == [config.os.path.join(config.ROOT, ".env")]


def test_accent_color():
    assert accent("#AA3300") == "#AA3300"
    assert accent("red; } body { display: none") == "#2f6fde"


def test_timezone(app, manager, order):
    assert str(zone("Нет/Такого")) == "UTC"
    with app.app_context():
        to_local = app.jinja_env.filters["dt"]
        assert to_local("2026-01-10T09:30:00+00:00") == "10.01.2026 12:30"
        assert to_local("") == ""


def test_demo_pdf_is_valid():
    pdf = make_pdf("Demo", "version 1", (0, 0, 1))
    assert looks_like(pdf, "application/pdf")
    assert pdf.rstrip().endswith(b"%%EOF")


def test_seed_demo(app, manager):
    r = app.test_cli_runner().invoke(args=["seed-demo"])
    assert r.exit_code == 0
    page = manager.c.get("/").get_data(as_text=True)
    assert "Кофейня «Зерно»" in page and "Табличка на дверь" in page
