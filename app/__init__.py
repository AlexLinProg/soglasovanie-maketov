import os
from datetime import datetime, timezone

from flask import Flask

from .config import from_env

STATUS_LABELS = {
    "waiting": "Ждёт ответа",
    "approved": "Согласовано",
    "changes": "Нужны правки",
}


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(from_env())
    if config:
        app.config.update(config)
    if not app.config["MANAGER_PASSWORD"]:
        raise RuntimeError("Задай MANAGER_PASSWORD в .env, без него в кабинет не войти")
    os.makedirs(app.config["DATA_DIR"], exist_ok=True)

    from . import csrf, db, demo, errors
    db.init_app(app)
    demo.init_app(app)
    csrf.init_app(app)
    errors.init_app(app)

    with app.app_context():
        db.init_db()

    from . import brand, client, manager
    app.register_blueprint(manager.bp)
    app.register_blueprint(client.bp)
    app.register_blueprint(brand.bp)

    @app.template_filter("status_label")
    def status_label(status):
        return STATUS_LABELS.get(status, status)

    @app.template_filter("dt")
    def local_time(value):
        # в базе время в UTC, показываем в поясе мастерской
        if not value:
            return ""
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            return value
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return moment.astimezone(app.config["TIMEZONE"]).strftime("%d.%m.%Y %H:%M")

    return app
