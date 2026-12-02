import re
from pathlib import Path
from uuid import uuid4

from flask import abort, current_app, send_from_directory, url_for
from PIL import Image

IMAGE_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
UPLOAD_NAME = re.compile(r"[0-9a-f]{32}\.(?:jpg|png|webp)")
ASSET_FOLDERS = {"album": "assets/album", "news": "assets"}
DEFAULT_NEWS_IMAGE = "Баннер_обложка_ВК.jpg"


def _directory(collection):
    return Path(current_app.config["DATA_DIR"]) / "media" / collection


def image_url(collection, filename):
    if UPLOAD_NAME.fullmatch(filename):
        return url_for("pages.uploaded_image", collection=collection, filename=filename)
    if collection == "news" and filename.startswith(("https://", "http://")):
        return filename
    return url_for("static", filename=f"{ASSET_FOLDERS[collection]}/{filename}")


def send_uploaded_image(collection, filename):
    if collection not in ASSET_FOLDERS or not UPLOAD_NAME.fullmatch(filename):
        abort(404)
    return send_from_directory(_directory(collection), filename)


def store_image(collection, upload):
    try:
        with Image.open(upload.stream, formats=tuple(IMAGE_FORMATS)) as image:
            width, height = image.size
            if width * height > 24_000_000:
                raise ValueError("Разрешение фото должно быть не больше 24 мегапикселей.")
            extension = IMAGE_FORMATS[image.format]
            image.verify()
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("Загрузите JPG, PNG или WebP размером до 8 МБ и 24 мегапикселей.") from error

    upload.stream.seek(0)
    filename = f"{uuid4().hex}.{extension}"
    directory = _directory(collection)
    directory.mkdir(parents=True, exist_ok=True)
    try:
        upload.save(directory / filename)
    except OSError:
        remove_image(collection, filename)
        raise
    return filename, width, height


def remove_image(collection, filename):
    if filename and UPLOAD_NAME.fullmatch(filename):
        try:
            (_directory(collection) / filename).unlink(missing_ok=True)
        except OSError:
            current_app.logger.exception("Не удалось удалить фото %s/%s", collection, filename)
