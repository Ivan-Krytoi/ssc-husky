# ССК «Хаски»

Сайт студенческого спортивного клуба на Flask и SQLite. Заявки, расписание, события и учётные записи хранятся в одной базе. GitHub Pages публикует статическое демо со ссылками на форму записи, актуальное расписание и панель основного сайта.

- [Статическое демо](https://ivan-krytoi.github.io/ssc-husky/)
- [Репозиторий](https://github.com/Ivan-Krytoi/ssc-husky)

## Локальный запуск

Выполните из корня проекта в PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app set-admin admin
.\.venv\Scripts\python.exe -m flask --app app run --port 5001
```

Команда `set-admin` запрашивает пароль дважды и скрывает ввод. Для локальной работы откройте [сайт](http://127.0.0.1:5001/) или [панель управления](http://127.0.0.1:5001/admin/).

## Первый продакшн-запуск в готовом Proxmox LXC

Выполните команды от root внутри уже запущенного контейнера Debian 12/13 с systemd. В примерах используется домен `ssc-husky.ru`. Для другого домена замените его в `/etc/ssc-husky.env` (`HUSKY_TRUSTED_HOSTS`), в настройках HTTPS и в командах проверки.

### 1. Установите зависимости и получите код

```bash
apt update
apt install -y git python3 python3-venv ca-certificates sqlite3 curl openssl

git clone --branch production --single-branch https://github.com/Ivan-Krytoi/ssc-husky.git /opt/ssc-husky
```

Если запускаете из готового архива, скопируйте `ssc-husky-lxc.zip` в `/root/` контейнера и выполните эти команды вместо `git clone`.

```bash
install -d -m 0755 /opt/ssc-husky
python3 -m zipfile -e /root/ssc-husky-lxc.zip /opt/ssc-husky
```

### 2. Создайте окружение, базу и первого администратора

```bash
cd /opt/ssc-husky
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

id -u ssc-husky >/dev/null 2>&1 || useradd --system --user-group --home-dir /var/lib/ssc-husky --shell /usr/sbin/nologin ssc-husky
install -d -m 0750 -o ssc-husky -g ssc-husky /var/lib/ssc-husky /var/lib/ssc-husky/data

if [ ! -e /etc/ssc-husky.env ]; then
  install -m 0600 deploy/ssc-husky.env.example /etc/ssc-husky.env
  printf 'HUSKY_SECRET_KEY=%s\n' "$(openssl rand -hex 32)" >> /etc/ssc-husky.env
fi

umask 027
runuser -u ssc-husky -- env HUSKY_DATA_DIR=/var/lib/ssc-husky .venv/bin/flask --app app set-admin admin
```

Задайте уникальный пароль для `admin` длиной от 14 символов. При первом запуске команда создаст `/var/lib/ssc-husky/data/haski.db` и заполнит её стартовым контентом проекта. Список заявок будет пустым. Новые фото будут сохраняться в `/var/lib/ssc-husky/leaders` и `/var/lib/ssc-husky/media`.

### 3. Запустите приложение через systemd

```bash
cd /opt/ssc-husky
install -m 0644 deploy/ssc-husky.service /etc/systemd/system/ssc-husky.service
systemctl daemon-reload
systemctl enable --now ssc-husky
curl -fsSI --retry 5 --retry-connrefused --retry-delay 1 -H 'Host: ssc-husky.ru' http://127.0.0.1:8000/
```

Gunicorn принимает запросы на `127.0.0.1:8000` внутри контейнера. При успешном запуске `curl` покажет HTTP 200.

### 4. Подключите HTTPS

Если HTTPS уже обслуживает прокси в контейнере, задайте для `ssc-husky.ru` upstream `http://127.0.0.1:8000`. Передавайте исходный `Host` и `X-Forwarded-Proto: https`. Если TLS завершается на отдельном прокси, используйте существующий вход в контейнер, который передаёт запросы Gunicorn с этими заголовками.

Если сайт будет принимать HTTPS через Caddy в контейнере, установите его командой `apt install -y caddy`. Добавьте блок из `/opt/ssc-husky/deploy/Caddyfile` в `/etc/caddy/Caddyfile`. Для экземпляра Caddy, выделенного под этот сайт, используйте `install -m 0644 /opt/ssc-husky/deploy/Caddyfile /etc/caddy/Caddyfile`. Для автоматического выпуска сертификата направьте DNS домена и внешний TCP-трафик на портах 80 и 443 на Caddy. [Документация Caddy по HTTPS](https://caddyserver.com/docs/automatic-https)

```bash
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl enable --now caddy
systemctl reload caddy
```

### 5. Проверьте сайт по публичному адресу

```bash
curl -fsSI https://ssc-husky.ru/
curl -fsSI https://ssc-husky.ru/join/
curl -fsSI https://ssc-husky.ru/admin/
```

В браузере войдите в `/admin/` под `admin`, откройте вкладку «Заявки» и убедитесь, что она пуста. Проверьте расписание на `/schedule/` и ссылку на согласие в форме `/join/`.

Для диагностики смотрите `journalctl -u ssc-husky -n 100 --no-pager`. Если используете Caddy, его журнал доступен через `journalctl -u caddy -n 100 --no-pager`.

## Обновление и резервная копия

Храните резервные копии SQLite и фотографий отдельно от кода и контейнера. Если в это время редактируют фото, остановите приложение на время копирования, чтобы записи в SQLite соответствовали файлам. [Документация SQLite по команде .backup](https://www.sqlite.org/cli.html)

```bash
umask 077
install -d -m 0700 /var/backups/ssc-husky
stamp=$(date +%F-%H%M%S)
sqlite3 /var/lib/ssc-husky/data/haski.db ".backup '/var/backups/ssc-husky/haski-$stamp.db'"
for folder in leaders media; do
  if [ -d "/var/lib/ssc-husky/$folder" ]; then
    tar -czf "/var/backups/ssc-husky/$folder-$stamp.tar.gz" -C /var/lib/ssc-husky "$folder"
  fi
done
```

Перед обновлением сделайте копию, обновите код в `/opt/ssc-husky` и установите зависимости командой `.venv/bin/python -m pip install -r requirements.txt`. Выполните `systemctl restart ssc-husky`. Сервис запускает `init-db` перед Gunicorn и обновляет схему с сохранением данных.

## Панель управления

- **Администратор** видит все заявки на вкладке «Заявки», включая контакты, время согласия и ссылку на его редакцию. Список разбит на страницы по 50 записей. На вкладке «Права доступа» администратор создаёт учётные записи, меняет пароли и отзывает доступ.
- **Администратор** добавляет, меняет и удаляет результаты, фото альбома и новости на вкладках «Результаты и медали», «Альбом» и «Новости». Раздел «Наши медали» автоматически показывает результаты с 1-го по 3-е место. Для новости можно загрузить обложку и указать ссылку на запись или видео ВК.
- **Администратор и редактор** могут добавлять, редактировать и удалять тренировки и события, менять пометки в карточках спортивных дисциплин и обновлять карточки руководителей. Изменения расписания видны сразу на публичных страницах.

Полный текст согласия доступен в форме записи и в подвале сайта. Для новой редакции добавьте отдельный шаблон в `templates/consent/` и допишите её номер в конец `CONSENT_VERSIONS` в `routes/forms.py`. Ссылки из ранее сохранённых заявок ведут на принятую редакцию.

## Экспорт статического демо

```powershell
.\.venv\Scripts\python.exe scripts/export_static.py out_dir
```

При другом основном домене установите `HUSKY_PUBLIC_URL` в окружении сборки. Экспорт использует временную базу с исходным расписанием.

## Проверки приложения

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
