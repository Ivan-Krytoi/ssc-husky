from flask import Flask, render_template

from db import init_app


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY="haski-dev-key-2026",
        TITLE_SUFFIX="ССК «Хаски»",
        TEMPLATES_AUTO_RELOAD=True,
        SEND_FILE_MAX_AGE_DEFAULT=604800,
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,  # до 8 МБ для загрузки фото руководителей
    )

    init_app(app)

    from routes.pages import bp as pages_bp
    from routes.forms import bp as forms_bp
    from routes.admin import bp as admin_bp

    app.register_blueprint(pages_bp)
    app.register_blueprint(forms_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template("404.html"), 404

    return app


app = create_app()
