from flask import render_template


def init_app(app):
    @app.errorhandler(404)
    def not_found(e):
        return render_template(
            "error.html", title="Не нашли",
            text="Такой страницы нет. Если это ссылка на макет, уточните её у менеджера.",
        ), 404

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("error.html", title="Что-то не так", text=e.description), 400

    @app.errorhandler(413)
    def too_large(e):
        mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return render_template(
            "error.html", title="Файл слишком большой",
            text=f"Можно загрузить до {mb} МБ. Сожмите PDF или сохраните картинку поменьше.",
        ), 413

    @app.after_request
    def no_sniff(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response
