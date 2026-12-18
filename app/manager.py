import functools
import hmac

from flask import (
    Blueprint, current_app, flash, redirect, render_template, request,
    session, url_for,
)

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
    return render_template("index.html")
