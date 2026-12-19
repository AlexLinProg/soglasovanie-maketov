from flask import (
    Blueprint, abort, flash, redirect, render_template, request, send_file, url_for,
)

from .db import get_db, now
from .files import stored_path

bp = Blueprint("client", __name__, url_prefix="/m")


def order_by_token(token):
    row = get_db().execute("SELECT * FROM orders WHERE token = ?", (token,)).fetchone()
    if row is None:
        abort(404)
    return row


def latest_version(order_id):
    return get_db().execute(
        "SELECT * FROM versions WHERE order_id = ? ORDER BY num DESC LIMIT 1", (order_id,)
    ).fetchone()


@bp.route("/<token>")
def view(token):
    order = order_by_token(token)
    versions = get_db().execute(
        "SELECT * FROM versions WHERE order_id = ? ORDER BY num DESC", (order["id"],)
    ).fetchall()
    current = versions[0] if versions else None
    return render_template("client.html", order=order, current=current, versions=versions)


@bp.route("/<token>/file/<int:num>")
def file(token, num):
    order = order_by_token(token)
    v = get_db().execute(
        "SELECT * FROM versions WHERE order_id = ? AND num = ?", (order["id"], num)
    ).fetchone()
    if v is None:
        abort(404)
    return send_file(stored_path(order["id"], v["stored"]), mimetype=v["mime"],
                     download_name=v["filename"])


def version_for_decision(order):
    """Версия, по которой клиент отвечает. None, если отвечать уже нельзя."""
    current = latest_version(order["id"])
    if current is None:
        return None
    # клиент мог держать страницу открытой, пока загрузили новую версию
    if request.form.get("version_id") != str(current["id"]):
        flash("Пока вы смотрели, загрузили новую версию макета. Посмотрите её, пожалуйста")
        return None
    if current["status"] != "waiting":
        return None
    return current


def save_decision(version, kind, name, comment=""):
    db = get_db()
    cur = db.execute(
        "UPDATE versions SET status = ? WHERE id = ? AND status = 'waiting'",
        (kind, version["id"]),
    )
    if cur.rowcount == 0:
        return False
    db.execute(
        "INSERT INTO decisions (version_id, kind, name, comment, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (version["id"], kind, name[:100], comment[:5000], now()),
    )
    db.commit()
    return True


@bp.route("/<token>/approve", methods=["POST"])
def approve(token):
    order = order_by_token(token)
    current = version_for_decision(order)
    if current is None:
        return redirect(url_for("client.view", token=token))
    name = request.form.get("name", "").strip()
    if not name:
        flash("Подпишитесь, пожалуйста, чтобы мы знали, кто согласовал")
        return redirect(url_for("client.view", token=token))
    if save_decision(current, "approved", name):
        flash("Спасибо! Макет ушёл в печать")
    return redirect(url_for("client.view", token=token))


@bp.route("/<token>/changes", methods=["POST"])
def changes(token):
    order = order_by_token(token)
    current = version_for_decision(order)
    if current is None:
        return redirect(url_for("client.view", token=token))
    comment = request.form.get("comment", "").strip()
    if not comment:
        flash("Напишите, что поправить")
        return redirect(url_for("client.view", token=token))
    name = request.form.get("name", "").strip()
    if save_decision(current, "changes", name, comment):
        flash("Правки отправлены, менеджер пришлёт новую версию")
    return redirect(url_for("client.view", token=token))
