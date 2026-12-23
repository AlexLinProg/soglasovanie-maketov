import functools
import hmac
import os
import secrets
import sqlite3

from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template, request,
    send_file, session, url_for,
)

from . import STATUS_LABELS
from .db import get_db, now
from .files import save_upload, stored_path

bp = Blueprint("manager", __name__)


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("manager"):
            return redirect(url_for("manager.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        password = request.form.get("password", "")
        if hmac.compare_digest(password, current_app.config["MANAGER_PASSWORD"]):
            session.clear()
            session["manager"] = True
            target = request.args.get("next", "")
            # только свои адреса, чтобы ссылкой не увели на чужой сайт
            if not target.startswith("/") or target.startswith("//") or "\\" in target:
                target = url_for("manager.index")
            return redirect(target)
        flash("Пароль не подошёл")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("manager.login"))


@bp.route("/")
@login_required
def index():
    # статус заказа = статус последней версии
    orders = get_db().execute(
        "SELECT o.*, v.num AS last_num, v.status AS status, v.uploaded_at AS last_upload"
        " FROM orders o LEFT JOIN versions v ON v.id = ("
        "   SELECT id FROM versions WHERE order_id = o.id ORDER BY num DESC LIMIT 1)"
        " ORDER BY o.id DESC"
    ).fetchall()

    # LIKE в sqlite не понимает регистр кириллицы, поэтому фильтрую тут,
    # заказов у мастерской не миллионы
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    if q:
        needle = q.casefold()
        orders = [o for o in orders
                  if needle in f"{o['id']} {o['title']} {o['client']}".casefold()]
    if status == "none":
        orders = [o for o in orders if o["status"] is None]
    elif status in STATUS_LABELS:
        orders = [o for o in orders if o["status"] == status]
    return render_template("index.html", orders=orders, q=q, status=status,
                           labels=STATUS_LABELS)


@bp.route("/orders/new", methods=["GET", "POST"])
@login_required
def new_order():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        client = request.form.get("client", "").strip()
        if not title:
            flash("Нужно название заказа")
            return render_template("new_order.html")
        db = get_db()
        cur = db.execute(
            "INSERT INTO orders (title, client, token, created_at) VALUES (?, ?, ?, ?)",
            (title, client, secrets.token_urlsafe(16), now()),
        )
        db.commit()
        return redirect(url_for("manager.order", order_id=cur.lastrowid))
    return render_template("new_order.html")


def get_order(order_id):
    row = get_db().execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        abort(404)
    return row


@bp.route("/orders/<int:order_id>")
@login_required
def order(order_id):
    row = get_order(order_id)
    db = get_db()
    versions = db.execute(
        "SELECT * FROM versions WHERE order_id = ? ORDER BY num DESC", (order_id,)
    ).fetchall()
    decisions = db.execute(
        "SELECT d.*, v.num FROM decisions d JOIN versions v ON v.id = d.version_id"
        " WHERE v.order_id = ? ORDER BY d.id DESC", (order_id,)
    ).fetchall()
    approved = db.execute(
        "SELECT v.*, d.name AS approved_by, d.created_at AS approved_at"
        " FROM versions v JOIN decisions d ON d.version_id = v.id AND d.kind = 'approved'"
        " WHERE v.order_id = ? ORDER BY v.num DESC LIMIT 1", (order_id,)
    ).fetchone()
    return render_template("order.html", order=row, versions=versions,
                           decisions=decisions, approved=approved)


@bp.route("/orders/<int:order_id>/upload", methods=["POST"])
@login_required
def upload(order_id):
    get_order(order_id)
    file = request.files.get("file")
    if not file or not file.filename:
        flash("Выбери файл")
        return redirect(url_for("manager.order", order_id=order_id))
    db = get_db()
    num = db.execute(
        "SELECT COALESCE(MAX(num), 0) + 1 FROM versions WHERE order_id = ?", (order_id,)
    ).fetchone()[0]
    info = save_upload(order_id, num, file)
    if info is None:
        flash("Такой файл не подойдёт, нужен PDF, PNG, JPG или WEBP")
        return redirect(url_for("manager.order", order_id=order_id))
    try:
        db.execute(
            "INSERT INTO versions (order_id, num, filename, stored, mime, size, sha256, note, uploaded_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (order_id, num, info["filename"], info["stored"], info["mime"], info["size"],
             info["sha256"], request.form.get("note", "").strip(), now()),
        )
        db.commit()
    except sqlite3.IntegrityError:
        # кто-то загрузил версию с тем же номером секундой раньше
        os.remove(stored_path(order_id, info["stored"]))
        flash("Одновременно загрузили другую версию, обнови страницу и попробуй ещё раз")
        return redirect(url_for("manager.order", order_id=order_id))
    flash(f"Версия {num} загружена")
    return redirect(url_for("manager.order", order_id=order_id))


@bp.route("/versions/<int:version_id>/file")
@login_required
def version_file(version_id):
    v = get_db().execute("SELECT * FROM versions WHERE id = ?", (version_id,)).fetchone()
    if v is None:
        abort(404)
    return send_file(stored_path(v["order_id"], v["stored"]), mimetype=v["mime"],
                     download_name=v["filename"], as_attachment="download" in request.args)
