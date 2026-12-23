"""Демо-данные, чтобы было что показать без своих макетов: flask --app app seed-demo"""
import secrets
from datetime import datetime, timedelta, timezone

import click
from flask.cli import with_appcontext

from .db import get_db
from .files import store_bytes


def ago(hours):
    moment = datetime.now(timezone.utc) - timedelta(hours=hours)
    return moment.isoformat(timespec="seconds")


def make_pdf(title, subtitle, color):
    """Простой одностраничный pdf: цветной фон и две строки текста.

    Шрифт встроенный Helvetica, поэтому текст латиницей.
    """
    r, g, b = color
    content = (
        f"{r} {g} {b} rg 0 0 255 142 re f\n"
        "1 1 1 rg\n"
        f"BT /F1 20 Tf 18 84 Td ({title}) Tj ET\n"
        f"BT /F1 11 Tf 18 56 Td ({subtitle}) Tj ET\n"
    ).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 255 142]"
        b" /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


# заказ, клиент, версии: (что поменялось, ответ клиента, кто, комментарий)
DEMO = [
    ("Визитки, 1000 шт", "Кофейня «Зерно»", [
        ("", "changes", "Анна", "Телефон крупнее и логотип чуть левее"),
        ("Увеличил телефон, сдвинул логотип", "approved", "Анна", ""),
    ]),
    ("Баннер 3x1 м", "Шиномонтаж на Садовой", [
        ("Первый вариант", None, "", ""),
    ]),
    ("Табличка на дверь", "Стоматология «Улыбка»", []),
]

COLORS = [(0.18, 0.44, 0.87), (0.85, 0.45, 0.1), (0.2, 0.6, 0.35)]


def seed():
    db = get_db()
    hours = 72
    for index, (title, client, versions) in enumerate(DEMO):
        cur = db.execute(
            "INSERT INTO orders (title, client, token, created_at) VALUES (?, ?, ?, ?)",
            (title, client, secrets.token_urlsafe(16), ago(hours)),
        )
        order_id = cur.lastrowid
        for num, (note, kind, name, comment) in enumerate(versions, start=1):
            hours -= 5
            data = make_pdf("Demo layout", f"version {num}", COLORS[index % len(COLORS)])
            info = store_bytes(order_id, num, f"maket-v{num}.pdf", data)
            cur = db.execute(
                "INSERT INTO versions (order_id, num, filename, stored, mime, size, sha256,"
                " note, status, uploaded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (order_id, num, info["filename"], info["stored"], "application/pdf",
                 info["size"], info["sha256"], note, kind or "waiting", ago(hours)),
            )
            if kind:
                hours -= 3
                db.execute(
                    "INSERT INTO decisions (version_id, kind, name, comment, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (cur.lastrowid, kind, name, comment, ago(hours)),
                )
    db.commit()


@click.command("seed-demo")
@with_appcontext
def seed_demo_command():
    seed()
    click.echo("демо-заказы добавлены")


def init_app(app):
    app.cli.add_command(seed_demo_command)
