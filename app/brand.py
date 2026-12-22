import os

from flask import Blueprint, abort, current_app, send_file

from .files import ALLOWED, extension

bp = Blueprint("brand", __name__)


def logo_path():
    path = current_app.config["STUDIO_LOGO"]
    if not path:
        return None
    if not os.path.isabs(path):
        path = os.path.join(current_app.root_path, "..", path)
    if extension(path) not in ALLOWED or extension(path) == "pdf" or not os.path.isfile(path):
        return None
    return path


@bp.route("/brand/logo")
def logo():
    path = logo_path()
    if path is None:
        abort(404)
    return send_file(path, max_age=3600)


@bp.app_context_processor
def studio():
    cfg = current_app.config
    return {
        "studio": {
            "name": cfg["STUDIO_NAME"],
            "contact": cfg["STUDIO_CONTACT"],
            "accent": cfg["ACCENT_COLOR"],
            "has_logo": logo_path() is not None,
        }
    }
