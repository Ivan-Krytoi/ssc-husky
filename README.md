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

## Развёртывание в Proxmox LXC

Пример рассчитан на Debian 12/13 с systemd. Gunicorn слушает `127.0.0.1:8000`, Caddy принимает запросы по HTTPS. SQLite и загруженные фото остаются в `/var/lib/ssc-husky` внутри контейнера. Используйте `ssc-husky.ru` или подставьте свой домен в конфигурацию окружения и Caddy.

### 1. Установите пакеты и перенесите код

Команды в контейнере выполняются от root. Скопируйте архив в контейнер по SSH или разверните ветку `production` из Git в `/opt/ssc-husky`.

```bash
apt update
apt install -y python3 python3-venv ca-certificates caddy sqlite3 curl openssl

id -u ssc-husky >/dev/null 2>&1 || useradd --system --user-group --home-dir /var/lib/ssc-husky --shell /usr/sbin/nologin ssc-husky
install -d -m 0750 -o ssc-husky -g ssc-husky /var/lib/ssc-husky /var/lib/ssc-husky/data
```

Скопируйте архив `ssc-husky-lxc.zip` по SSH. Если нужен новый архив, соберите его в PowerShell из корня проекта. Замените `LXC_IP` на адрес контейнера.

```powershell
Compress-Archive -Path README.md,app.py,db.py,media.py,security.py,schema.sql,requirements.txt,migrations,routes,templates,static,deploy -DestinationPath ../ssc-husky-lxc.zip
scp ../ssc-husky-lxc.zip root@LXC_IP:/root/
```

Распакуйте архив в контейнере.

```bash
install -d -m 0755 /opt/ssc-husky
python3 -m zipfile -e /root/ssc-husky-lxc.zip /opt/ssc-husky
```

Создайте виртуальное окружение и установите зависимости.

```bash
cd /opt/ssc-husky
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### 2. Подготовьте данные и администратора

Для нового сайта пропустите перенос базы. При переезде сначала сделайте резервную копию существующей SQLite на исходном сервере, затем поместите копию в каталог данных контейнера **до первого запуска сервиса**. Если база в целевом каталоге уже существует, сначала сохраните её отдельно.

```bash
# На исходном сервере
umask 077
sqlite3 instance/data/haski.db ".backup '/root/haski-before-lxc.db'"

# В целевом контейнере после переноса копии в /root/
install -m 0640 -o ssc-husky -g ssc-husky /root/haski-before-lxc.db /var/lib/ssc-husky/data/haski.db
```

Фото, ранее загруженные в `static/assets/leaders/`, перенесите вместе с кодом. Загруженные фото руководителей находятся в `/var/lib/ssc-husky/leaders`, а фото альбома и новостей — в `/var/lib/ssc-husky/media`. При переезде сохраните эти каталоги и владельца `ssc-husky`. Если прежний сайт использовал Supabase, перед переключением выгрузите нужные записи и сверяйте их с локальной копией. Старая форма могла создавать дубли в двух базах. После переключения закройте доступ старого сайта к заявкам в Supabase, включая публичную вставку и чтение авторизованными пользователями.

```bash
cd /opt/ssc-husky
if [ ! -e /etc/ssc-husky.env ]; then
  install -m 0600 deploy/ssc-husky.env.example /etc/ssc-husky.env
  printf 'HUSKY_SECRET_KEY=%s\n' "$(openssl rand -hex 32)" >> /etc/ssc-husky.env
fi

umask 027
runuser -u ssc-husky -- env HUSKY_DATA_DIR=/var/lib/ssc-husky .venv/bin/flask --app app set-admin admin
```

`set-admin` создаёт администратора или меняет пароль указанной учётной записи. Старые демонстрационные пароли заблокированы. Для нескольких разрешённых доменов укажите их через пробел в кавычках в `HUSKY_TRUSTED_HOSTS` в файле `/etc/ssc-husky.env`.

### 3. Запустите сервис и HTTPS

```bash
cd /opt/ssc-husky
install -m 0644 deploy/ssc-husky.service /etc/systemd/system/ssc-husky.service
systemctl daemon-reload
systemctl enable --now ssc-husky
curl -fsSI -H 'Host: ssc-husky.ru' http://127.0.0.1:8000/
```

Если Caddy в контейнере выделен для этого сайта, установите конфигурацию из проекта. Если он уже обслуживает другие сайты, добавьте блок `ssc-husky.ru` в существующий Caddyfile. Для публичного HTTPS направьте DNS домена и TCP-порты 80 и 443 на Caddy. Порт приложения 8000 остаётся локальным. [Документация Caddy по HTTPS](https://caddyserver.com/docs/automatic-https)

```bash
install -m 0644 deploy/Caddyfile /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl enable --now caddy
systemctl reload caddy
curl -fsSI https://ssc-husky.ru/
```

Для диагностики используйте `journalctl -u ssc-husky -u caddy -n 100 --no-pager`. При использовании другого reverse proxy он должен передавать исходный `Host`, обслуживать HTTPS и направлять запросы на Gunicorn через локальный прокси в контейнере.

### Обновление и резервная копия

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

Перед обновлением сделайте копию, обновите код в `/opt/ssc-husky` и установите зависимости командой `.venv/bin/python -m pip install -r requirements.txt`. Выполните `systemctl restart ssc-husky`. Сервис запускает `init-db` перед Gunicorn. Команда создаёт базу при первом запуске и обновляет существующую схему с сохранением данных. Для старых заявок без отметки поля согласия остаются пустыми.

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
