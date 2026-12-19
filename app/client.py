from flask import Blueprint, abort, render_template, send_file

from .db import get_db
from .files import stored_path

bp = Blueprint("client", __name__, url_prefix="/m")


def order_by_token(token):
    row = get_db().execute("SELECT * FROM orders WHERE token = ?", (token,)).fetchone()
    if row is None:
        abort(404)
    return row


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
