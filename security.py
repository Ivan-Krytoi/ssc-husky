from hmac import compare_digest
from secrets import token_urlsafe

from flask import abort, request, session

MIN_PASSWORD_LENGTH = 14
MAX_PASSWORD_LENGTH = 256
OLD_DEMO_PASSWORDS = {"haski-demo-2026", "haski-editor-2026"}


def valid_new_password(password):
    return (
        MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
        and password not in OLD_DEMO_PASSWORDS
    )


def csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = token_urlsafe(32)
    return session["_csrf_token"]


def init_csrf(app):
    app.add_template_global(csrf_token)

    @app.before_request
    def validate_form():
        if request.method != "POST" or request.endpoint is None:
            return
        expected = session.get("_csrf_token")
        submitted = request.form.get("_csrf_token", "")
        if not expected or not compare_digest(expected.encode(), submitted.encode()):
            abort(400, description="Срок действия формы истёк. Обновите страницу и попробуйте снова.")
