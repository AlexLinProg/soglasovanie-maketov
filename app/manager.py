import functools
import hmac
import secrets

from flask import (
    Blueprint, current_app, flash, redirect, render_template, request,
    session, url_for,
)

from .db import get_db, now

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
            return redirect(url_for("manager.index"))
        flash("Пароль не подошёл")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("manager.login"))


@bp.route("/")
@login_required
def index():
    orders = get_db().execute(
        "SELECT * FROM orders ORDER BY id DESC"
    ).fetchall()
    return render_template("index.html", orders=orders)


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


@bp.route("/orders/<int:order_id>")
@login_required
def order(order_id):
    row = get_db().execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        return "Нет такого заказа", 404
    return render_template("order.html", order=row)
