import os

from flask import Flask

STATUS_LABELS = {
    "waiting": "Ждёт ответа",
    "approved": "Согласовано",
    "changes": "Нужны правки",
}


def create_app(config=None):
    app = Flask(__name__)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(root, "data")
    app.config["SECRET_KEY"] = "dev"
    app.config["MANAGER_PASSWORD"] = "admin"
    app.config["DATA_DIR"] = data_dir
    app.config["DATABASE"] = os.path.join(data_dir, "app.db")
    app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024
    if config:
        app.config.update(config)
    os.makedirs(app.config["DATA_DIR"], exist_ok=True)

    from . import csrf, db, errors
    db.init_app(app)
    csrf.init_app(app)
    errors.init_app(app)

    with app.app_context():
        db.init_db()

    from . import client, manager
    app.register_blueprint(manager.bp)
    app.register_blueprint(client.bp)

    @app.template_filter("status_label")
    def status_label(status):
        return STATUS_LABELS.get(status, status)

    return app
