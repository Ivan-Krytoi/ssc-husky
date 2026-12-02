import os
from pathlib import Path
from secrets import token_hex

from flask import Flask, render_template, request

from db import init_app
from security import init_csrf


def create_app(config=None):
    app = Flask(__name__)
    production = os.environ.get("HUSKY_ENV") == "production"
    secret_key = os.environ.get("HUSKY_SECRET_KEY")
    data_dir = os.environ.get("HUSKY_DATA_DIR")
    database_url = os.environ.get("HUSKY_DATABASE_URL")
    trusted_hosts = os.environ.get("HUSKY_TRUSTED_HOSTS", "").split()
    if production and (not secret_key or len(secret_key) < 32 or not data_dir or not database_url or not trusted_hosts):
        raise RuntimeError(
            "В production задайте HUSKY_SECRET_KEY (от 32 символов), "
            "HUSKY_DATA_DIR, HUSKY_DATABASE_URL и HUSKY_TRUSTED_HOSTS."
        )

    app.config.from_mapping(
        SECRET_KEY=secret_key or token_hex(32),
        TITLE_SUFFIX="ССК «Хаски»",
        DATA_DIR=Path(data_dir or app.instance_path),
        DATABASE_URL=database_url,
        PUBLIC_URL=os.environ.get("HUSKY_PUBLIC_URL", "https://ssc-husky.ru").rstrip("/"),
        STATIC_EXPORT=False,
        SESSION_COOKIE_SECURE=production,
        SESSION_COOKIE_SAMESITE="Lax",
        TRUSTED_HOSTS=trusted_hosts or None,
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
    )
    if config is not None:
        app.config.update(config)

    init_app(app)
    init_csrf(app)

    from routes.pages import bp as pages_bp
    from routes.forms import bp as forms_bp
    from routes.admin import bp as admin_bp
    from routes.admin_content import bp as admin_content_bp

    app.register_blueprint(pages_bp)
    app.register_blueprint(forms_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(admin_content_bp)

    @app.after_request
    def set_response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.blueprint in ("admin", "admin_content") or request.endpoint == "forms.join":
            response.headers["Cache-Control"] = "no-store"
        elif production and request.endpoint == "static" and response.status_code in (200, 206, 304):
            response.cache_control.no_cache = None
            response.cache_control.public = True
            response.cache_control.max_age = 7 * 24 * 60 * 60
        return response

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template("404.html"), 404

    return app


app = create_app()
