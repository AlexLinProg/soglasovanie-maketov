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


@bp.route("/<token>/approve", methods=["POST"])
def approve(token):
    order = order_by_token(token)
    current = latest_version(order["id"])
    if current is None or current["status"] != "waiting":
        return redirect(url_for("client.view", token=token))
    name = request.form.get("name", "").strip()
    if not name:
        flash("Подпишитесь, пожалуйста, чтобы мы знали, кто согласовал")
        return redirect(url_for("client.view", token=token))
    db = get_db()
    db.execute("UPDATE versions SET status = 'approved' WHERE id = ?", (current["id"],))
    db.execute(
        "INSERT INTO decisions (version_id, kind, name, created_at) VALUES (?, 'approved', ?, ?)",
        (current["id"], name[:100], now()),
    )
    db.commit()
    flash("Спасибо! Макет ушёл в печать")
    return redirect(url_for("client.view", token=token))


@bp.route("/<token>/changes", methods=["POST"])
def changes(token):
    order = order_by_token(token)
    current = latest_version(order["id"])
    if current is None or current["status"] != "waiting":
        return redirect(url_for("client.view", token=token))
    comment = request.form.get("comment", "").strip()
    if not comment:
        flash("Напишите, что поправить")
        return redirect(url_for("client.view", token=token))
    db = get_db()
    db.execute("UPDATE versions SET status = 'changes' WHERE id = ?", (current["id"],))
    db.execute(
        "INSERT INTO decisions (version_id, kind, name, comment, created_at)"
        " VALUES (?, 'changes', ?, ?, ?)",
        (current["id"], request.form.get("name", "").strip()[:100], comment[:5000], now()),
    )
    db.commit()
    flash("Правки отправлены, менеджер пришлёт новую версию")
    return redirect(url_for("client.view", token=token))
