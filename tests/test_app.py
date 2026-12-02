import io
import os
import re
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from PIL import Image
from werkzeug.security import generate_password_hash

from app import create_app
from db import get_db, init_db, temporary_schema


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_database_url = os.environ.get("HUSKY_TEST_DATABASE_URL")
        if not cls.test_database_url:
            raise RuntimeError("Укажите строку подключения тестовой PostgreSQL в HUSKY_TEST_DATABASE_URL.")

    def setUp(self):
        data_dir = self.enterContext(tempfile.TemporaryDirectory())
        database_url = self.enterContext(temporary_schema(self.test_database_url))
        self.app = create_app({"TESTING": True, "DATA_DIR": Path(data_dir), "DATABASE_URL": database_url})
        with self.app.app_context():
            init_db()

    def token(self, client, path):
        response = client.get(path)
        self.assertEqual(response.status_code, 200)
        match = re.search(rb'name="_csrf_token" value="([^"]+)"', response.data)
        self.assertIsNotNone(match)
        return match[1].decode()

    def login(self, username, password, tab="trainings"):
        client = self.app.test_client()
        token = self.token(client, f"/admin/?tab={tab}")
        response = client.post("/admin/login/", data={
            "_csrf_token": token, "username": username, "password": password, "tab": tab,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, f"/admin/?tab={tab}")
        return client

    def create_admin(self):
        password = "test administrator password"
        result = self.app.test_cli_runner().invoke(
            args=["set-admin", "admin"], input=f"{password}\n{password}\n",
        )
        self.assertEqual(result.exit_code, 0, (result.output, result.exception))
        return password

    def content_post(self, admin, path, expected_status=303, **fields):
        tab = path.split("/")[2]
        fields["_csrf_token"] = self.token(admin, f"/admin/?tab={tab}")
        response = admin.post(path, data=fields)
        self.assertEqual(response.status_code, expected_status)
        return response

    def record(self, table, column, value):
        with self.app.app_context():
            return get_db().execute(f"SELECT * FROM {table} WHERE {column} = %s", (value,)).fetchone()

    @staticmethod
    def photo(color):
        data = io.BytesIO()
        Image.new("RGB", (4, 4), color).save(data, "PNG")
        data.seek(0)
        return data, "photo.png"

    def test_application_requires_consent_and_records_version_and_time(self):
        client = self.app.test_client()
        form = client.get("/join/").get_data(as_text=True)
        checkbox = re.search(r'<input id="f-consent"[^>]+>', form)[0]
        self.assertIn("required", checkbox)
        self.assertNotIn("checked", checkbox)
        self.assertIn('href="/consent/v1/"', form)
        self.assertEqual(client.get("/consent/v1/").status_code, 200)
        self.assertEqual(client.get("/consent/v999/").status_code, 404)

        fields = {"name": "Заявитель", "group": "М-103", "discipline": "Волейбол", "contact": "fixture@example.test"}
        self.assertEqual(client.post("/join/", data={**fields, "consent": "v1"}).status_code, 400)
        fields["_csrf_token"] = self.token(client, "/join/")
        for extra in ({}, {"consent": "v0"}, {"consent": "off"}):
            with self.subTest(extra=extra):
                self.assertEqual(client.post("/join/", data={**fields, **extra}).status_code, 400)
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT count(*) AS total FROM applications").fetchone()["total"], 0)

        response = client.post("/join/", data={**fields, "consent": "v1"})
        self.assertEqual(response.status_code, 303)
        self.assertIn("Заявка принята!", client.get(response.location).get_data(as_text=True))
        self.assertNotIn("Заявка принята!", client.get("/join/?sent=1").get_data(as_text=True))
        with self.app.app_context():
            row = get_db().execute("SELECT * FROM applications").fetchone()
            self.assertEqual(row["contact"], fields["contact"])
            self.assertEqual(row["consent_version"], "v1")
            self.assertEqual(row["consent_at"], row["created_at"])
            self.assertIsNotNone(row["consent_at"].utcoffset())
        admin = self.login("admin", self.create_admin(), "applications")
        applications = admin.get("/admin/?tab=applications").get_data(as_text=True)
        self.assertRegex(applications, r'<time datetime="\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z">')

    def test_only_admins_can_open_paginated_applications(self):
        password = self.create_admin()
        with self.app.app_context():
            db = get_db()
            with db.transaction(), db.cursor() as cursor:
                db.execute(
                    "INSERT INTO admins (username, password_hash, role) VALUES ('editor', %s, 'editor')",
                    (generate_password_hash("test editor password"),),
                )
                cursor.executemany(
                    "INSERT INTO applications (name, group_name, discipline, contact) VALUES (%s, %s, %s, %s)",
                    [(f"Заявка {number:03}", "М-103", "Дартс", f"fixture{number:03}@example.test")
                     for number in range(1, 52)],
                )

        path = "/admin/?tab=applications"
        anonymous = self.app.test_client()
        self.assertNotIn(b"@example.test", anonymous.get(path).data)
        editor = self.login("editor", "test editor password")
        self.assertNotIn(b"tab=applications", editor.get("/admin/").data)
        self.assertEqual(editor.get(path).status_code, 403)

        admin = self.login("admin", password, "applications")
        first_page = admin.get(path)
        second_page = admin.get(f"{path}&page=2")
        self.assertEqual(first_page.headers["Cache-Control"], "no-store")
        self.assertIn(b"fixture051@example.test", first_page.data)
        self.assertNotIn(b"fixture001@example.test", first_page.data)
        self.assertIn(b"fixture001@example.test", second_page.data)
        self.assertIn("Отметка отсутствует", second_page.get_data(as_text=True))

    def test_schedule_changes_are_public_and_posts_require_csrf(self):
        admin = self.login("admin", self.create_admin())
        slot = {"day_of_week": "Воскресенье", "time_slot": "11:00 – 12:00",
                "discipline": "Дартс", "place": "Fixture Sports Hall"}
        self.assertEqual(admin.post("/admin/trainings/add/", data=slot).status_code, 400)
        slot["_csrf_token"] = self.token(admin, "/admin/")
        self.assertEqual(admin.post("/admin/trainings/add/", data=slot).status_code, 302)

        visitor = self.app.test_client()
        schedule = visitor.get("/schedule/").data
        self.assertIn(b"Fixture Sports Hall", schedule)
        self.assertIn(b"https://yandex.ru/maps/", schedule)
        self.assertIn(b"Fixture%20Sports%20Hall", schedule)
        with self.app.app_context():
            slot_id = get_db().execute("SELECT id FROM trainings WHERE place = %s", (slot["place"],)).fetchone()["id"]
        slot["place"] = "Updated Sports Hall"
        self.assertEqual(admin.post(f"/admin/trainings/{slot_id}/update/", data=slot).status_code, 302)
        self.assertIn(b"Updated Sports Hall", visitor.get("/schedule/").data)
        self.assertEqual(admin.post(f"/admin/trainings/{slot_id}/delete/", data=slot).status_code, 302)
        self.assertNotIn(b"Updated Sports Hall", visitor.get("/schedule/").data)

    def test_tournament_changes_are_public(self):
        admin = self.login("admin", self.create_admin())
        visitor = self.app.test_client()
        event = {"title": "Training cup", "discipline": "Дартс", "event_date": "15.01.2027", "status": "soon"}
        self.content_post(admin, "/admin/events/add/", expected_status=302, **event)
        self.assertIn(b"Training cup", visitor.get("/schedule/").data)
        event_id = self.record("events", "title", event["title"])["id"]
        event["title"] = "Updated training cup"
        self.content_post(admin, f"/admin/events/{event_id}/update/", expected_status=302, **event)
        self.assertIn(b"Updated training cup", visitor.get("/schedule/").data)
        self.content_post(admin, f"/admin/events/{event_id}/delete/", expected_status=302)
        self.assertNotIn(b"Updated training cup", visitor.get("/schedule/").data)

    def test_results_and_our_medals_use_the_same_records(self):
        admin = self.login("admin", self.create_admin())
        visitor = self.app.test_client()
        fields = {"competition": "Fixture championship", "group_name": "Husky Team", "place": 2,
                  "updated_at": "31.01.2027", "points": "10", "note": "Final"}
        self.content_post(admin, "/admin/results/add/", **fields)
        for page in ("/results/", "/about/"):
            self.assertIn(b"Fixture championship", visitor.get(page).data)
        item = self.record("results", "competition", fields["competition"])["id"]
        fields.update(competition="Updated championship", place=4)
        self.content_post(admin, f"/admin/results/{item}/update/", **fields)
        self.assertIn(b"Updated championship", visitor.get("/results/").data)
        self.assertNotIn(b"Fixture championship", visitor.get("/about/").data)
        self.assertNotIn(b"Updated championship", visitor.get("/about/").data)
        fields["place"] = 1
        self.content_post(admin, f"/admin/results/{item}/update/", **fields)
        self.assertIn(b"Updated championship", visitor.get("/about/").data)
        self.content_post(admin, f"/admin/results/{item}/delete/")
        for page in ("/results/", "/about/"):
            self.assertNotIn(b"Updated championship", visitor.get(page).data)

    def test_album_add_replace_delete_and_feature_an_upload(self):
        admin = self.login("admin", self.create_admin())
        visitor = self.app.test_client()
        fields = {"title": "Fixture photo", "cat": "darts", "featured": "1"}
        self.content_post(admin, "/admin/album/add/", **fields, image=self.photo("red"))
        row = self.record("album", "title", fields["title"])
        self.assertEqual((row["width"], row["height"]), (4, 4))
        first_url = f"/media/album/{row['file']}"
        album = visitor.get("/album/").data
        self.assertIn(first_url.encode(), album)
        self.assertIn(b'width="4" height="4"', album)
        with visitor.get(first_url) as image:
            self.assertEqual(image.mimetype, "image/png")
            self.assertEqual(image.data, self.photo("red")[0].read())

        fields.update(title="Replaced photo", cat="volleyball")
        self.content_post(admin, f"/admin/album/{row['id']}/update/", **fields, image=self.photo("blue"))
        filename = self.record("album", "id", row["id"])["file"]
        latest_url = f"/media/album/{filename}"
        html = visitor.get("/album/").data
        self.assertIn(b"Replaced photo", html)
        self.assertIn(latest_url.encode(), html)
        self.assertEqual(visitor.get(first_url).status_code, 404)
        self.content_post(admin, f"/admin/album/{row['id']}/delete/")
        self.assertNotIn(b"Replaced photo", visitor.get("/album/").data)
        self.assertEqual(visitor.get(latest_url).status_code, 404)

    def test_news_editable_cover_and_vk_link(self):
        admin = self.login("admin", self.create_admin())
        visitor = self.app.test_client()
        fields = {"title": "Fixture news", "category": "Матчи", "body": "Match announcement", "date": "15.01.2027",
                  "vk_url": "https://vk.ru/wall-227779289_366"}
        self.content_post(admin, "/admin/news/add/", **fields, image=self.photo("green"))
        news = self.record("news", "title", fields["title"])
        image_url = f"/media/news/{news['image']}"
        public = visitor.get("/news/").get_data(as_text=True)
        self.assertIn(f'href="{fields["vk_url"]}"', public)
        self.assertIn(image_url, public)
        self.assertIn("Fixture news", public)

        fields.update(title="Updated news", body="New text", vk_url="https://vk.com/wall-227779289_367")
        self.content_post(admin, f"/admin/news/{news['id']}/update/", **fields)
        public = visitor.get("/news/").get_data(as_text=True)
        self.assertIn(f'href="{fields["vk_url"]}"', public)
        self.assertIn("New text", public)
        self.assertIn(image_url, public)
        self.content_post(admin, f"/admin/news/{news['id']}/update/", **(fields | {"vk_url": "https://example.test/"}))
        self.assertEqual(self.record("news", "id", news["id"])["vk_url"], fields["vk_url"])
        self.content_post(admin, f"/admin/news/{news['id']}/delete/")
        self.assertNotIn(b"Updated news", visitor.get("/news/").data)
        self.assertEqual(visitor.get(image_url).status_code, 404)

    def test_init_db_can_be_repeated_without_resetting_content(self):
        with self.app.app_context():
            get_db().execute("UPDATE news SET title = 'Existing news' WHERE id = 1")
            get_db().execute("UPDATE album SET title = 'Existing album photo' WHERE id = 5")
            get_db().execute("DELETE FROM album WHERE id = 6")

        runner = self.app.test_cli_runner()
        for _ in range(2):
            result = runner.invoke(args=["init-db"])
            self.assertEqual(result.exit_code, 0, (result.output, result.exception))

        news = self.record("news", "id", 1)
        self.assertEqual(news["title"], "Existing news")
        self.assertEqual(news["vk_url"], "https://vk.ru/wall-227779289_138")
        photo = self.record("album", "id", 5)
        self.assertEqual(photo["title"], "Existing album photo")
        with Image.open(Path(self.app.root_path, "static", "assets", "album", photo["file"])) as original:
            self.assertEqual((photo["width"], photo["height"]), original.size)
        self.assertIsNone(self.record("album", "id", 6))

    def test_concurrent_album_uploads_keep_one_cover(self):
        password = self.create_admin()
        editors = [self.login("admin", password, "album") for _ in range(2)]
        with self.app.app_context():
            get_db().execute("UPDATE album SET featured = 0")
        barrier = Barrier(2)

        def upload(arguments):
            browser, color = arguments
            token = self.token(browser, "/admin/?tab=album")
            barrier.wait(timeout=5)
            return browser.post("/admin/album/add/", data={
                "_csrf_token": token, "title": f"Photo {color}", "cat": "volleyball",
                "featured": "1", "image": self.photo(color),
            }).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(upload, zip(editors, ("red", "blue"))))
        self.assertEqual(statuses, [303, 303])
        self.assertIsNotNone(self.record("album", "title", "Photo red"))
        self.assertIsNotNone(self.record("album", "title", "Photo blue"))
        with self.app.app_context():
            covers = get_db().execute("SELECT title FROM album WHERE featured = 1").fetchall()
        self.assertEqual(len(covers), 1)
        self.assertIn(covers[0]["title"], ("Photo red", "Photo blue"))

    def test_existing_database_receives_the_updated_public_content(self):
        database_url = self.enterContext(temporary_schema(self.test_database_url))
        app = create_app({"TESTING": True, "DATABASE_URL": database_url, "DATA_DIR": self.app.config["DATA_DIR"]})
        with app.app_context():
            db = get_db()
            db.execute(Path(app.root_path, "schema.sql").read_text(encoding="utf-8"), prepare=False)
            db.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY)")
            db.execute("INSERT INTO schema_migrations VALUES (1)")
            db.execute("UPDATE trainings SET note = 'Training note to retain' WHERE id = 1")
            db.execute("UPDATE results SET points = 'Points to retain' WHERE id = 1")
            db.execute("UPDATE disciplines SET schedule_note = 'Updated volleyball time' WHERE slug = 'volleyball'")
            db.execute(
                "INSERT INTO applications (name, group_name, discipline, contact) "
                "VALUES ('Existing applicant', 'Group', 'Дартс', 'fixture@example.test')"
            )
            init_db()

            partners = db.execute("SELECT slug FROM partners ORDER BY sort, id").fetchall()
            self.assertEqual([row["slug"] for row in partners], ["inueco", "assk", "urk"])
            disciplines = db.execute("SELECT name FROM disciplines ORDER BY sort, id").fetchall()
            self.assertEqual([row["name"] for row in disciplines],
                             ["Волейбол", "Мини-футбол", "Баскетбол 5×5", "Баскетбол 3×3", "Тренажерный зал"])
            self.assertEqual(db.execute("SELECT COUNT(*) AS total FROM album").fetchone()["total"], 22)
            self.assertEqual(db.execute("SELECT discipline FROM applications").fetchone()["discipline"], "Дартс")
            self.assertEqual(db.execute("SELECT note FROM trainings WHERE id = 1").fetchone()["note"], "Training note to retain")
            self.assertEqual(db.execute("SELECT points FROM results WHERE id = 1").fetchone()["points"], "Points to retain")

        visitor = app.test_client()
        self.assertEqual(visitor.get("/partners/").data.count(b"card partner-card"), 3)
        sport = visitor.get("/sport/").get_data(as_text=True)
        self.assertIn("Updated volleyball time", sport)
        self.assertEqual(sport.count("data-discipline-slug="), 5)
        self.assertNotIn("Команда и имидж", visitor.get("/album/").get_data(as_text=True))
        self.assertNotIn("Статус / Примечание", visitor.get("/schedule/").get_data(as_text=True))
        self.assertNotIn("Training note to retain", visitor.get("/schedule/").get_data(as_text=True))
        self.assertNotIn(">Очки<", visitor.get("/results/").get_data(as_text=True))
        self.assertNotIn("Points to retain", visitor.get("/results/").get_data(as_text=True))

        about = visitor.get("/about/").data
        for filename in ("vasiliev-portrait.jpg", "komissarova-portrait.jpg"):
            path = f"/static/assets/leaders/{filename}"
            self.assertIn(path.encode(), about)
            with visitor.get(path) as response:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, "image/jpeg")
