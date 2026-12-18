import os

from flask import Flask, render_template


def create_app():
    app = Flask(__name__)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(root, "data")
    app.config["SECRET_KEY"] = "dev"
    app.config["DATA_DIR"] = data_dir
    app.config["DATABASE"] = os.path.join(data_dir, "app.db")
    os.makedirs(data_dir, exist_ok=True)

    from . import db
    db.init_app(app)

    with app.app_context():
        db.init_db()

    @app.route("/")
    def index():
        return render_template("index.html")

    return app
