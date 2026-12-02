# ССК «Хаски»

Сайт студенческого спортивного клуба на Flask и PostgreSQL. Заявки, расписание, события и учётные записи хранятся в PostgreSQL. GitHub Pages публикует статическое демо со ссылками на форму записи, актуальное расписание и панель основного сайта.

- [Статическое демо](https://ivan-krytoi.github.io/ssc-husky/)
- [Репозиторий](https://github.com/Ivan-Krytoi/ssc-husky)

## Локальный запуск

Создайте отдельную БД PostgreSQL для разработки. Роль из строки подключения должна быть владельцем базы. Выполните из корня проекта в PowerShell.

```powershell
$env:HUSKY_DATABASE_URL = 'postgresql://husky_dev:YOUR_PASSWORD@127.0.0.1/ssc_husky_dev'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app set-admin admin
.\.venv\Scripts\python.exe -m flask --app app run --port 5001
```

Команда `set-admin` запрашивает пароль дважды и скрывает ввод. Для локальной работы откройте [сайт](http://127.0.0.1:5001/) или [панель управления](http://127.0.0.1:5001/admin/).

## Первый продакшн-запуск в готовом Proxmox LXC

Выполните команды от root внутри уже запущенного контейнера Debian 12/13 с systemd. PostgreSQL и приложение работают в одном LXC. При первом запуске приложение заполнит новую БД стартовым контентом проекта, а список заявок будет пустым.

В примерах используется домен `ssc-husky.ru`. Для другого домена замените его в `/etc/ssc-husky.env` (`HUSKY_TRUSTED_HOSTS`), в настройках HTTPS и в командах проверки.

### 1. Установите зависимости и получите код

```bash
apt update
apt install -y git python3 python3-venv ca-certificates postgresql curl openssl

git clone --branch production --single-branch https://github.com/Ivan-Krytoi/ssc-husky.git /opt/ssc-husky
```

Если в `/opt/ssc-husky` уже есть рабочая копия ветки `production`, обновите её командой `git -C /opt/ssc-husky pull --ff-only origin production`.

Если запускаете из готового архива, скопируйте `ssc-husky-lxc.zip` в `/root/` контейнера и выполните эти команды вместо `git clone`.

```bash
install -d -m 0755 /opt/ssc-husky
python3 -m zipfile -e /root/ssc-husky-lxc.zip /opt/ssc-husky
```

### 2. Создайте роль и базу PostgreSQL

```bash
id -u ssc-husky >/dev/null 2>&1 || useradd --system --user-group --home-dir /var/lib/ssc-husky --shell /usr/sbin/nologin ssc-husky
install -d -m 0750 -o ssc-husky -g ssc-husky /var/lib/ssc-husky

systemctl enable --now postgresql
runuser -u postgres -- createuser --no-superuser --no-createdb --no-createrole ssc-husky
runuser -u postgres -- createdb --owner=ssc-husky --encoding=UTF8 --template=template0 ssc_husky
runuser -u ssc-husky -- psql -h /var/run/postgresql -U ssc-husky -d ssc_husky -c 'SELECT current_user, current_database();'
```

Последняя команда должна показать роль `ssc-husky` и БД `ssc_husky`. Приложение подключается через Unix-сокет `/var/run/postgresql` с аутентификацией `peer` по системному имени пользователя. [Документация PostgreSQL по peer-аутентификации](https://www.postgresql.org/docs/17/auth-peer.html)

Если в контейнере уже настроен собственный `pg_hba.conf` и проверка запрашивает пароль или отклоняет подключение, найдите файл командой `runuser -u postgres -- psql -Atc 'SHOW hba_file'`. Добавьте строку `local ssc_husky ssc-husky peer` перед общей строкой для локальных подключений. Перечитайте конфигурацию командой `runuser -u postgres -- psql -c 'SELECT pg_reload_conf();'` и повторите проверку подключения.

### 3. Установите приложение и создайте администратора

```bash
cd /opt/ssc-husky
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

if [ ! -e /etc/ssc-husky.env ]; then
  install -m 0600 deploy/ssc-husky.env.example /etc/ssc-husky.env
  printf 'HUSKY_SECRET_KEY=%s\n' "$(openssl rand -hex 32)" >> /etc/ssc-husky.env
fi
if ! grep -q '^HUSKY_DATABASE_URL=' /etc/ssc-husky.env; then
  grep '^HUSKY_DATABASE_URL=' deploy/ssc-husky.env.example >> /etc/ssc-husky.env
fi

(
  umask 027
  set -a
  . /etc/ssc-husky.env
  set +a
  runuser -u ssc-husky -- .venv/bin/flask --app app init-db &&
  runuser -u ssc-husky -- .venv/bin/flask --app app set-admin admin
)
```

Задайте уникальный пароль для `admin` длиной от 14 символов. `init-db` создаёт таблицы и стартовые записи в `ssc_husky`. Загруженные фото сохраняются в `/var/lib/ssc-husky/leaders` и `/var/lib/ssc-husky/media`.

### 4. Запустите приложение через systemd

```bash
cd /opt/ssc-husky
install -m 0644 deploy/ssc-husky.service /etc/systemd/system/ssc-husky.service
systemctl daemon-reload
systemctl enable ssc-husky
systemctl restart ssc-husky
curl -fsSI --retry 5 --retry-connrefused --retry-delay 1 -H 'Host: ssc-husky.ru' http://127.0.0.1:8000/
```

Gunicorn принимает запросы на `127.0.0.1:8000` внутри контейнера. При успешном запуске `curl` покажет HTTP 200.

### 5. Подключите HTTPS

Если HTTPS уже обслуживает прокси в контейнере, задайте для `ssc-husky.ru` upstream `http://127.0.0.1:8000`. Передавайте исходный `Host` и `X-Forwarded-Proto: https`. Если TLS завершается на отдельном прокси, используйте существующий вход в контейнер, который передаёт запросы Gunicorn с этими заголовками.

Если сайт будет принимать HTTPS через Caddy в контейнере, установите его командой `apt install -y caddy`. Добавьте блок из `/opt/ssc-husky/deploy/Caddyfile` в `/etc/caddy/Caddyfile`. Для экземпляра Caddy, выделенного под этот сайт, используйте `install -m 0644 /opt/ssc-husky/deploy/Caddyfile /etc/caddy/Caddyfile`. Для автоматического выпуска сертификата направьте DNS домена и внешний TCP-трафик на портах 80 и 443 на Caddy. [Документация Caddy по HTTPS](https://caddyserver.com/docs/automatic-https)

```bash
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl enable --now caddy
systemctl reload caddy
```

### 6. Проверьте сайт по публичному адресу

```bash
curl -fsSI https://ssc-husky.ru/
curl -fsSI https://ssc-husky.ru/join/
curl -fsSI https://ssc-husky.ru/admin/
```

В браузере войдите в `/admin/` под `admin`, откройте вкладку «Заявки» и убедитесь, что она пуста. Проверьте расписание на `/schedule/` и ссылку на согласие в форме `/join/`.

Для диагностики приложения смотрите `journalctl -u ssc-husky -n 100 --no-pager`. Состояние кластера PostgreSQL покажет `pg_lsclusters`. Если используете Caddy, его журнал доступен через `journalctl -u caddy -n 100 --no-pager`.

## Обновление и резервная копия

Храните резервные копии PostgreSQL и фотографий отдельно от кода и контейнера. Если в это время редактируют фото, остановите приложение на время копирования, чтобы записи в базе соответствовали файлам. [Документация PostgreSQL по pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html)

```bash
umask 077
install -d -m 0700 /var/backups/ssc-husky
stamp=$(date +%F-%H%M%S)
runuser -u ssc-husky -- pg_dump -h /var/run/postgresql -U ssc-husky -d ssc_husky -Fc > "/var/backups/ssc-husky/ssc-husky-$stamp.dump"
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

Экспорт использует `HUSKY_DATABASE_URL` и создаёт временную схему со стартовым контентом. Роль подключения должна иметь право создавать схемы. При другом основном домене установите `HUSKY_PUBLIC_URL` в окружении сборки.

## Проверки приложения

```powershell
$env:HUSKY_TEST_DATABASE_URL = 'postgresql://husky_dev:YOUR_PASSWORD@127.0.0.1/ssc_husky_dev'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Тесты создают и удаляют собственные временные схемы в указанной БД.
