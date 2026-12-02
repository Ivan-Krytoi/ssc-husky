# -*- coding: utf-8 -*-
"""Экспорт статического демо для GitHub Pages (ветка gh-pages).

Превращает живой Flask-сайт в набор статических HTML:
    python scripts/export_static.py <куда экспортировать>

Правила, сложившиеся в репо:
  • страницы кладутся в папки: /album/ -> album/index.html;
  • страницы записи и админки ведут на основной сайт;
  • внутренние href/src "/..." переписываются в "/ssc-husky/..." (базовый путь Pages);
  • static/ копируется целиком (картинки, css, js).
Запускать при поднятом живом сервере не нужно — рендер идёт через test_client.
"""
import os
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from db import init_db, temporary_schema  # noqa: E402
from routes.forms import CONSENT_VERSIONS  # noqa: E402

BASE = "/ssc-husky"          # префикс GitHub Pages (имя репозитория)
PAGES = [
    "", "about", "partners", "sport", "schedule", "results", "news", "album",
    "join", "admin", "consent", *(f"consent/{version}" for version in CONSENT_VERSIONS),
]


def rewrite(html: str) -> str:
    # внутренние ссылки и статика -> /ssc-husky/...
    html = re.sub(r'(href|src|action)="/(?!ssc-husky/|https?://|mailto:|tel:)([^"]*)"',
                  r'\1="%s/\2"' % BASE, html)
    return html


def main(out_dir: str) -> None:
    out = Path(out_dir)
    with temporary_schema(os.environ.get("HUSKY_DATABASE_URL")) as database_url, TemporaryDirectory(
        prefix="husky-static-"
    ) as data_dir:
        app = create_app({
            "DATA_DIR": Path(data_dir),
            "DATABASE_URL": database_url,
            "STATIC_EXPORT": True,
            "TRUSTED_HOSTS": None,
        })
        with app.app_context():
            init_db()

        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        client = app.test_client()
        for page in PAGES:
            url = "/" if page == "" else ("/" + page + "/")
            resp = client.get(url)
            if resp.status_code != 200:
                raise RuntimeError(f"Ошибка экспорта {url}: HTTP {resp.status_code}")
            html = rewrite(resp.get_data(as_text=True))
            folder = out if page == "" else (out / page)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "index.html").write_text(html, encoding="utf-8", newline="\n")
            print(f"[ok] {url} -> {(folder / 'index.html').relative_to(out)}")
        # 404.html в корне (Pages использует его)
        resp = client.get("/unknown-page/")
        html = rewrite(resp.get_data(as_text=True))
        (out / "404.html").write_text(html, encoding="utf-8", newline="\n")
        print("[ok] 404.html")

    # статика целиком
    shutil.copytree(ROOT / "static", out / "static")
    print(f"[done] экспорт: {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python scripts/export_static.py <out-dir>")
        sys.exit(2)
    main(sys.argv[1])
