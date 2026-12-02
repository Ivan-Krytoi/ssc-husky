-- ============================================================
-- ССК «ХАСКИ» — схема для Supabase (PostgreSQL)
-- Перенос schema.sql (SQLite) + политики доступа для редакторов.
-- RLS: контент читается всеми; менять расписание, события и фото
-- могут авторизованные пользователи Supabase Auth (админ и те,
-- кому выдан доступ в Authentication -> Users).
-- ============================================================

-- ---------- Дисциплины клуба ----------
create table if not exists disciplines (
  id            bigint generated always as identity primary key,
  slug          text not null unique,
  name          text not null,
  icon          text not null default 'medal',
  badge         text,
  description   text not null,
  schedule_note text default 'расписание уточняется',
  sort          integer not null default 0
);

-- ---------- Еженедельное расписание тренировок ----------
create table if not exists trainings (
  id          bigint generated always as identity primary key,
  day_of_week text not null,
  time_slot   text not null,
  discipline  text not null,
  place       text not null,
  coach       text default '',
  note        text default '',
  sort        integer not null default 0
);

-- ---------- События календаря ----------
create table if not exists events (
  id         bigint generated always as identity primary key,
  title      text not null,
  discipline text not null,
  event_date text,
  place      text,
  status     text not null default 'soon' check (status in ('done','soon','tbd')),
  result     text,
  sort       integer not null default 0
);

-- ---------- Результаты ----------
create table if not exists results (
  id           bigint generated always as identity primary key,
  competition  text not null,
  place        integer not null,
  group_name   text not null,
  points       text default '[уточняется]',
  note         text,
  updated_at   text not null default ''
);

-- ---------- Достижения в цифрах ----------
create table if not exists stats (
  key    text primary key,
  value  integer not null,
  label  text not null,
  suffix text default ''
);

-- ---------- Новости ----------
create table if not exists news (
  id       bigint generated always as identity primary key,
  date     text not null,
  category text not null,
  title    text not null,
  body     text not null,
  image    text default 'Баннер_обложка_ВК.jpg',
  post_url text not null default 'https://vk.ru/ssc_husky_official',
  sort     integer not null default 0
);
alter table news add column if not exists post_url text not null default 'https://vk.ru/ssc_husky_official';

-- ---------- Руководство клуба ----------
create table if not exists leaders (
  id       bigint generated always as identity primary key,
  slug     text not null unique,
  name     text not null,
  role     text not null,
  initials text not null,
  photo    text default '',
  sort     integer not null default 0
);

-- ---------- Партнёры клуба ----------
create table if not exists partners (
  id          bigint generated always as identity primary key,
  slug        text not null unique,
  name        text not null,
  category    text not null,
  icon        text not null default 'shield',
  description text not null,
  url         text default '',
  sort        integer not null default 0
);

-- ---------- Заявки на пробное занятие ----------
create table if not exists applications (
  id         bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  name       text not null check (char_length(name) between 2 and 100),
  group_name text not null check (char_length(group_name) between 1 and 50),
  discipline text not null check (char_length(discipline) between 1 and 100),
  contact    text not null check (char_length(contact) between 3 and 100),
  status     text not null default 'Новая'
);

-- ---------- Обратная связь ----------
create table if not exists messages (
  id         bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  name       text not null check (char_length(name) between 2 and 100),
  contact    text not null check (char_length(contact) between 3 and 100),
  body       text not null check (char_length(body) between 5 and 2000)
);

-- ============================================================
-- RLS (защита строк)
-- ============================================================
alter table disciplines  enable row level security;
alter table trainings    enable row level security;
alter table events       enable row level security;
alter table results      enable row level security;
alter table stats        enable row level security;
alter table news         enable row level security;
alter table leaders      enable row level security;
alter table partners     enable row level security;
alter table applications enable row level security;
alter table messages     enable row level security;

drop policy if exists "public read disciplines" on disciplines;
create policy "public read disciplines" on disciplines for select to anon, authenticated using (true);

drop policy if exists "public read trainings" on trainings;
create policy "public read trainings" on trainings for select to anon, authenticated using (true);

drop policy if exists "public read events" on events;
create policy "public read events" on events for select to anon, authenticated using (true);

drop policy if exists "public read results" on results;
create policy "public read results" on results for select to anon, authenticated using (true);

drop policy if exists "public read stats" on stats;
create policy "public read stats" on stats for select to anon, authenticated using (true);

drop policy if exists "public read news" on news;
create policy "public read news" on news for select to anon, authenticated using (true);

drop policy if exists "public read leaders" on leaders;
create policy "public read leaders" on leaders for select to anon, authenticated using (true);

drop policy if exists "public read partners" on partners;
create policy "public read partners" on partners for select to anon, authenticated using (true);

-- Заявки и сообщения: аноним может только отправить (INSERT),
-- а авторизованные редакторы/админы могут просматривать заявки.
drop policy if exists "anon insert applications" on applications;
create policy "anon insert applications" on applications for insert to anon, authenticated with check (true);

drop policy if exists "authenticated read applications" on applications;
create policy "authenticated read applications" on applications for select to authenticated using (true);

drop policy if exists "anon insert messages" on messages;
create policy "anon insert messages" on messages for insert to anon, authenticated with check (true);

-- Редактирование расписания, событий, дисциплин и фото руководителей:
-- доступно авторизованным пользователям (админ и редакторы из Supabase Auth).
drop policy if exists "editors manage trainings" on trainings;
create policy "editors manage trainings" on trainings for all to authenticated using (true) with check (true);

drop policy if exists "editors manage events" on events;
create policy "editors manage events" on events for all to authenticated using (true) with check (true);

drop policy if exists "editors update disciplines" on disciplines;
create policy "editors update disciplines" on disciplines for update to authenticated using (true) with check (true);

drop policy if exists "editors update leaders" on leaders;
create policy "editors update leaders" on leaders for update to authenticated using (true) with check (true);

-- ============================================================
-- Первичные данные (сид), факты из сообщества ВК
-- ============================================================
insert into disciplines (slug, name, icon, badge, description, schedule_note, sort) values
  ('football',   'Мини-футбол',      'football',   'Спартакиада вуза',      'Зачёт между группами. Сентябрьский тур: золото у М-103.', 'Вт 18:30, зал 201 — уточняется', 1),
  ('basket3x3',  'Баскетбол 3×3',    'basketball', '1 место УниверЛиги',    'Победители областной Универсиады 2026, лучший игрок — Коржов Евгений.', 'Чт 20:00, спортзал — уточняется', 2),
  ('volleyball', 'Волейбол',         'volleyball', 'Финалист сезона 24/25', 'Спартакиада вуза: две ветки — основная и финальная.', 'Пн 19:00, зал 102 — уточняется', 3),
  ('fidgetal',   'Фиджитал-спорт',   'gamepad',    'Турнир «Баскетбол»',    'Спорт и цифровые технологии — начинаем новые дисциплины.', 'Пт 17:30, формат уточняется', 4),
  ('darts',      'Дартс',            'target',     'Чемпионат 24/25',       'Точный на прицеле? Клуб держит чемпионат каждый сезон.', 'Ср 18:00, по расписанию', 5),
  ('cross',      'Кросс',            'runner',     'УниверЛига',            'Команда из 12 человек — 4 место в командном зачёте кросса Универсиады.', 'Сб 10:00, стадион — уточняется', 6)
on conflict (slug) do update set icon = excluded.icon, schedule_note = excluded.schedule_note;

insert into trainings (day_of_week, time_slot, discipline, place, coach, note, sort)
select * from (values
  ('Понедельник', '19:00 – 20:30', 'Волейбол',        'Спортзал ЮУТУ, зал 102',         'Сборная и общая секция', 'время уточняется', 1),
  ('Вторник',     '18:30 – 20:00', 'Мини-футбол',     'Площадка ЮУТУ, зал 201',         'Общая секция',           'время уточняется', 2),
  ('Среда',       '18:00 – 19:30', 'Дартс',           'Комсомольский пр., 113а',        'Открытая секция',        'по расписанию клуба', 3),
  ('Четверг',     '20:00 – 21:30', 'Баскетбол 3×3',   'Спортзал ЮУТУ',                  'Сборная ЮУТУ',           'время уточняется', 4),
  ('Пятница',     '17:30 – 19:00', 'Фиджитал-спорт',  'Киберкласс и спортзал ЮУТУ',     'Игровые составы',        'формат уточняется', 5),
  ('Суббота',     '10:00 – 11:30', 'Кросс',           'Городской стадион / лыжная база','Команда УниверЛиги',     'по погоде, уточняется', 6)
) as seed(day_of_week, time_slot, discipline, place, coach, note, sort)
where not exists (select 1 from trainings limit 1);

insert into events (title, discipline, event_date, place, status, result, sort)
select * from (values
  ('Кросс Универсиады',                      'кросс',      '29.09.2026', 'городская лыжная база, Челябинск', 'done', '4 место командой (12 человек)', 1),
  ('Спартакиада · мини-футбол',              'мини-футбол','30.09.2026', 'площадка ЮУТУ, Комсомольский пр., 113а', 'done', '1 место — М-103, 2 — З-113, 3 — ТД-206', 2),
  ('Универсиада · волейбол',                 'волейбол',   null,         null, 'tbd', null, 3),
  ('Спартакиада · мини-футбол, ранние туры', 'мини-футбол',null,         '[уточнить из расписания]', 'soon', null, 4)
) as seed(title, discipline, event_date, place, status, result, sort)
where not exists (select 1 from events limit 1);

insert into results (competition, place, group_name, points, note, updated_at)
select * from (values
  ('Спартакиада · мини-футбол, внутренний зачёт', 1, 'М-103',  '[уточняется]', 'сентябрьский тур', '30.09.2026'),
  ('Спартакиада · мини-футбол, внутренний зачёт', 2, 'З-113',  '[уточняется]', 'сентябрьский тур', '30.09.2026'),
  ('Спартакиада · мини-футбол, внутренний зачёт', 3, 'ТД-206', '[уточняется]', 'сентябрьский тур', '30.09.2026')
) as seed(competition, place, group_name, points, note, updated_at)
where not exists (select 1 from results limit 1);

insert into stats (key, value, label, suffix) values
  ('founded',     2012, 'год основания клуба', ''),
  ('disciplines',    6, 'спортивных дисциплин', ''),
  ('photos',       430, 'фото в архиве клуба', '+'),
  ('cross_team',    12, 'человек — команда кросса', '')
on conflict (key) do nothing;

insert into news (date, category, title, body, image, post_url, sort)
select * from (values
  ('01.10.2026', 'спорт клуба', 'Студенческий спорт Южного Урала: итоги и новые цели', 'Совещание РССС в УралГУФК: клуб «Хаски» — о перспективах регионального студенческого спорта.', 'news/news_138.jpg', 'https://vk.ru/wall-227779289_138', 1),
  ('02.10.2026', 'мини-футбол', 'Спартакиада: золото у М-103',   '30 сентября на площадке ЮУТУ прошли соревнования внутренней спартакиады по мини-футболу.', 'news/news_136.jpg', 'https://vk.ru/wall-227779289_136', 2),
  ('28.09.2026', 'баскетбол',   'ЮУТУ — победители турнира 3×3 Универсиады', 'Наши юноши первые; лучший игрок турнира — Коржов Евгений.', 'news/news_131.jpg', 'https://vk.ru/wall-227779289_131', 3)
) as seed(date, category, title, body, image, post_url, sort)
where not exists (select 1 from news limit 1);

update news set image = 'news/news_138.jpg', post_url = 'https://vk.ru/wall-227779289_138' where sort = 1;
update news set image = 'news/news_136.jpg', post_url = 'https://vk.ru/wall-227779289_136' where sort = 2;
update news set image = 'news/news_131.jpg', post_url = 'https://vk.ru/wall-227779289_131' where sort = 3;

insert into leaders (slug, name, role, initials, photo, sort) values
  ('vasiliev',    'Сергей Александрович Васильев', 'Руководитель студенческого спортивного клуба «Хаски»', 'СВ', '', 1),
  ('komissarova', 'Снежана Андреевна Комиссарова', 'Специалист отдела по воспитательной работе и молодёжной политике ЮУТУ', 'СК', '', 2)
on conflict (slug) do nothing;

insert into partners (slug, name, category, icon, description, url, sort) values
  ('inueco',     'Южно-Уральский технологический университет', 'Базовый вуз клуба',      'university', 'Родной университет ССК «Хаски»: спортивная инфраструктура, поддержка сборных команд и проведение внутренней спартакиады с 2012 года.', 'https://www.inueco.ru/', 1),
  ('rsss',       'Российский студенческий спортивный союз',    'Федеральный партнёр',    'globe',      'Всероссийская организация студенческого спорта: региональные совещания, календари Универсиад и развитие клубного движения Южного Урала.', 'https://studsport.ru/', 2),
  ('assk',       'АССК России',                                'Ассоциация клубов',      'trophy',     'Ассоциация студенческих спортивных клубов России: образовательные проекты, всероссийские фестивали и номинация «Спортивное сообщество года».', 'https://asskr.ru/', 3),
  ('univerliga', 'Проект «УниверЛига Регионов»',               'Региональная лига',      'medal',      'Соревновательная площадка студенческих сборных региона по баскетболу 3×3, лёгкоатлетическому кроссу, волейболу и командным видам спорта.', 'https://vk.ru/ssc_husky_official', 4),
  ('urk',        'Уральский региональный колледж',             'Образовательный партнёр','handshake',  'Партнёр по совместным турнирам, товарищеским матчам и развитию молодёжной спортивной среды в Челябинске.', 'https://urk74.ru/', 5),
  ('tankograd',  'АСБ «Танкоград»',                            'Медиа и трансляции',     'video',      'Освещение студенческих баскетбольных турниров Челябинска, прямые эфиры матчей и медиаподдержка игр сборной клуба.', 'https://vk.ru/asb.tankograd', 6)
on conflict (slug) do nothing;
