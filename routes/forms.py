from flask import (
    Blueprint, abort, current_app, flash, get_flashed_messages, redirect, render_template, request, url_for,
)

from db import get_db

bp = Blueprint("forms", __name__)

CONSENT_VERSIONS = ("v1",)
CONSENT_VERSION = CONSENT_VERSIONS[-1]
FIELD_LIMITS = {"name": 150, "group": 120, "contact": 200}


@bp.route("/join/", methods=["GET", "POST"])
def join():
    if current_app.config["STATIC_EXPORT"]:
        return render_template("join.html")

    db = get_db()
    disciplines = [row["name"] for row in db.execute("SELECT name FROM disciplines ORDER BY sort, id")]
    disciplines.append("Другое")

    values = {}
    error = None
    consent_given = False
    if request.method == "POST":
        values = {name: request.form.get(name, "").strip() for name in FIELD_LIMITS}
        values["discipline"] = request.form.get("discipline", "").strip()
        consent_given = request.form.getlist("consent") == [CONSENT_VERSION]
        if not consent_given:
            error = "Поставьте отметку о согласии на обработку персональных данных."
        elif not all(0 < len(values[name]) <= limit for name, limit in FIELD_LIMITS.items()):
            error = "Заполните имя, вуз или группу и контакт с учётом допустимой длины полей."
        elif values["discipline"] not in disciplines:
            error = "Выберите спортивную дисциплину."
        else:
            with db:
                db.execute(
                    "INSERT INTO applications (name, group_name, discipline, contact, consent_at, consent_version) "
                    "VALUES (?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), ?)",
                    (values["name"], values["group"], values["discipline"], values["contact"], CONSENT_VERSION),
                )
            flash("Заявка принята!", "application_received")
            return redirect(url_for("forms.join"), code=303)

    return render_template(
        "join.html",
        sent=bool(get_flashed_messages(category_filter=["application_received"])),
        error=error,
        values=values,
        disciplines=disciplines,
        field_limits=FIELD_LIMITS,
        consent_version=CONSENT_VERSION,
        consent_given=consent_given,
    ), 400 if error else 200


@bp.get("/consent/", defaults={"version": None})
@bp.get("/consent/<version>/")
def consent(version):
    version = version or CONSENT_VERSION
    if version not in CONSENT_VERSIONS:
        abort(404)
    return render_template(f"consent/{version}.html")
