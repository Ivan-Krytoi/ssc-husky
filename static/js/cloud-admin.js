// ============================================================
// Облачная админ-панель ССК «Хаски» для GitHub Pages (Supabase Auth + REST)
// Активируется автоматически на статической сборке (html[data-static="1"]).
// Позволяет администратору и любому редактору из Supabase Auth
// полностью менять расписание тренировок, события и карточки с сайта.
// ============================================================
(function () {
  'use strict';
  if (!document.documentElement.hasAttribute('data-static')) return;

  var mount = document.getElementById('cloudAdminMount');
  var flaskRoot = document.getElementById('flaskAdminRoot');
  if (!mount || !flaskRoot) return;

  flaskRoot.hidden = true;
  mount.hidden = false;

  var SUPABASE_URL = 'https://zvoenupgvmtulfkgwzyf.supabase.co';
  var ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inp2b2VudXBndm10dWxma2d3enlmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTUwODgwNDQsImV4cCI6MjExMDY2NDA0NH0.rGtJNX9Wgucf4ugnTQVyUUBbXNh3_VvhuIlUWYP_FSs';
  var STORAGE_KEY = 'husky-sb-auth';
  var DAYS = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'];

  var state = {
    session: loadSession(),
    tab: 'trainings',
    flash: null,
    trainings: [],
    events: [],
    disciplines: [],
    leaders: []
  };

  function loadSession() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  }

  function saveSession(sess) {
    state.session = sess;
    try {
      if (sess) localStorage.setItem(STORAGE_KEY, JSON.stringify(sess));
      else localStorage.removeItem(STORAGE_KEY);
    } catch (e) {}
  }

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function svg(id) {
    return '<svg class="svg-icon svg-inline" width="24" height="24" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><use href="#i-' + id + '"></use></svg>';
  }

  function invalidatePublicCache() {
    try {
      Object.keys(sessionStorage).forEach(function (k) {
        if (k.indexOf('husky-cloud-cache:') === 0) sessionStorage.removeItem(k);
      });
    } catch (e) {}
  }

  function api(path, opts) {
    opts = opts || {};
    var method = opts.method || 'GET';
    var token = state.session && state.session.access_token ? state.session.access_token : ANON_KEY;
    var headers = {
      'apikey': ANON_KEY,
      'Authorization': 'Bearer ' + token,
      'Content-Type': 'application/json'
    };
    if (opts.prefer) headers['Prefer'] = opts.prefer;
    var ctrl = typeof AbortController === 'function' ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, 10000) : null;
    return fetch(SUPABASE_URL + path, {
      method: method,
      signal: ctrl ? ctrl.signal : undefined,
      headers: headers,
      body: opts.body ? JSON.stringify(opts.body) : undefined
    }).then(function (res) {
      if (timer) clearTimeout(timer);
      if (method !== 'GET' && res.ok) invalidatePublicCache();
      if (res.status === 401) {
        saveSession(null);
        state.flash = { type: 'error', text: 'Сессия истекла — войдите заново.' };
        render();
        throw new Error('Unauthorized');
      }
      if (!res.ok) {
        return res.json().catch(function () { return {}; }).then(function (err) {
          throw new Error(err.message || err.msg || err.error_description || ('HTTP ' + res.status));
        });
      }
      if (res.status === 204) return null;
      return res.text().then(function (t) { return t ? JSON.parse(t) : null; });
    }).catch(function (err) {
      if (timer) clearTimeout(timer);
      throw err;
    });
  }

  function loadAllData() {
    return Promise.all([
      api('/rest/v1/trainings?select=*&order=sort.asc,id.asc').catch(function () { return []; }),
      api('/rest/v1/events?select=*&order=sort.asc,id.asc').catch(function () { return []; }),
      api('/rest/v1/disciplines?select=*&order=sort.asc,id.asc').catch(function () { return []; }),
      api('/rest/v1/leaders?select=*&order=sort.asc,id.asc').catch(function () { return []; })
    ]).then(function (res) {
      state.trainings = res[0] || [];
      state.events = res[1] || [];
      state.disciplines = res[2] || [];
      state.leaders = res[3] || [];
      render();
    });
  }

  function renderNotice() {
    if (!state.flash) return '';
    var cls = state.flash.type === 'error' ? 'notice notice--error' : 'notice';
    return '<div class="' + cls + '" role="alert">' + esc(state.flash.text) + '</div>';
  }

  function renderLogin() {
    mount.innerHTML = renderNotice() +
      '<div class="admin-auth-card card">' +
        '<div class="section__head" style="margin-bottom: var(--sp-16)">' +
          '<p class="overline">Облачный доступ · Supabase Auth</p>' +
          '<h1 id="admin-title" style="font-size: var(--fs-h2)">Вход в управление расписанием</h1>' +
          '<p class="section__lead">Войдите по Email и паролю администратора или редактора клуба, чтобы менять расписание прямо на сайте.</p>' +
        '</div>' +
        '<form id="sbLoginForm" class="admin-login-form">' +
          '<div class="field">' +
            '<label for="sb-email">Email организатора / редактора</label>' +
            '<input class="input" id="sb-email" name="email" type="email" required autocomplete="email" placeholder="admin@inueco.ru">' +
          '</div>' +
          '<div class="field">' +
            '<label for="sb-pass">Пароль</label>' +
            '<input class="input" id="sb-pass" name="password" type="password" required autocomplete="current-password" placeholder="••••••••">' +
          '</div>' +
          '<button class="btn btn--primary" type="submit">' + svg('lock') + ' Войти</button>' +
        '</form>' +
        '<p class="field__hint" style="margin-top: var(--sp-16); margin-bottom: 0">' +
          'Выдать доступ новому редактору владелец клуба может в панели Supabase → Authentication → Users → Add user.' +
        '</p>' +
      '</div>';

    document.getElementById('sbLoginForm').addEventListener('submit', function (e) {
      e.preventDefault();
      var f = e.target;
      var email = f.elements['email'].value.trim();
      var password = f.elements['password'].value;
      fetch(SUPABASE_URL + '/auth/v1/token?grant_type=password', {
        method: 'POST',
        headers: { 'apikey': ANON_KEY, 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email, password: password })
      }).then(function (r) {
        return r.json().then(function (d) {
          if (!r.ok) throw new Error(d.error_description || d.msg || 'Неверный Email или пароль.');
          return d;
        });
      }).then(function (sess) {
        saveSession(sess);
        state.flash = { type: 'ok', text: 'Вход выполнен: ' + (sess.user && sess.user.email ? sess.user.email : email) };
        loadAllData();
      }).catch(function (err) {
        state.flash = { type: 'error', text: err.message || 'Ошибка входа.' };
        render();
      });
    });
  }

  function renderTrainingsTab() {
    var dayOpts = DAYS.map(function (d) { return '<option value="' + esc(d) + '">' + esc(d) + '</option>'; }).join('');
    var rowsHtml = state.trainings.map(function (t) {
      var selDays = DAYS.map(function (d) {
        return '<option value="' + esc(d) + '"' + (d === t.day_of_week ? ' selected' : '') + '>' + esc(d) + '</option>';
      }).join('');
      return '<div class="card admin-row-card">' +
        '<form class="admin-grid-form" data-update-training="' + t.id + '">' +
          '<div class="field"><label>День недели</label><select class="select" name="day_of_week">' + selDays + '</select></div>' +
          '<div class="field"><label>Время</label><input class="input" name="time_slot" required value="' + esc(t.time_slot) + '"></div>' +
          '<div class="field"><label>Дисциплина</label><input class="input" name="discipline" required value="' + esc(t.discipline) + '"></div>' +
          '<div class="field"><label>Зал / площадка</label><input class="input" name="place" required value="' + esc(t.place) + '"></div>' +
          '<div class="field"><label>Группа / тренер</label><input class="input" name="coach" value="' + esc(t.coach || '') + '"></div>' +
          '<div class="field"><label>Пометка</label><input class="input" name="note" value="' + esc(t.note || '') + '"></div>' +
          '<div class="field"><label>Порядок</label><input class="input" name="sort" type="number" value="' + esc(t.sort || 0) + '"></div>' +
          '<div class="field admin-row-card__btns"><button class="btn btn--primary" type="submit">' + svg('check') + ' Сохранить</button></div>' +
        '</form>' +
        '<div class="admin-delete-inline"><button class="btn btn--danger" type="button" data-delete-training="' + t.id + '">' + svg('trash') + ' Удалить</button></div>' +
      '</div>';
    }).join('') || '<p class="section__lead">Записей в расписании пока нет (выполните обновлённый scripts/supabase_schema.sql или добавьте слот выше).</p>';

    var discHtml = state.disciplines.map(function (d) {
      return '<form class="card admin-disc-row" data-update-disc="' + d.id + '">' +
        '<div class="admin-disc-row__title"><b>' + esc(d.name) + '</b></div>' +
        '<div class="field" style="margin:0; flex: 1 1 260px"><input class="input" name="schedule_note" value="' + esc(d.schedule_note || '') + '" placeholder="Вт 18:30, зал 201"></div>' +
        '<div class="field" style="margin:0; flex: 0 1 220px"><input class="input" name="badge" value="' + esc(d.badge || '') + '"></div>' +
        '<button class="btn btn--secondary" type="submit">Обновить</button>' +
      '</form>';
    }).join('');

    return '<div class="card admin-panel">' +
      '<h2 style="font-size: var(--fs-h3)">Добавить тренировку в расписание</h2>' +
      '<form id="sbAddTraining" class="admin-grid-form">' +
        '<div class="field"><label>День недели</label><select class="select" name="day_of_week">' + dayOpts + '</select></div>' +
        '<div class="field"><label>Время</label><input class="input" name="time_slot" required placeholder="18:30 – 20:00"></div>' +
        '<div class="field"><label>Дисциплина</label><input class="input" name="discipline" required placeholder="Мини-футбол"></div>' +
        '<div class="field"><label>Зал / площадка</label><input class="input" name="place" required placeholder="Спортзал ЮУТУ, зал 201"></div>' +
        '<div class="field"><label>Группа / тренер</label><input class="input" name="coach" placeholder="Общая секция"></div>' +
        '<div class="field"><label>Пометка</label><input class="input" name="note" placeholder="по расписанию"></div>' +
        '<div class="field"><label>Порядок</label><input class="input" name="sort" type="number" value="' + (state.trainings.length + 1) + '"></div>' +
        '<div class="field admin-grid-form__submit"><button class="btn btn--primary" type="submit">' + svg('plus') + ' Добавить слот</button></div>' +
      '</form>' +
    '</div>' +
    '<h2 style="font-size: var(--fs-h3); margin-top: var(--sp-32)">Текущие слоты расписания</h2>' +
    '<div class="admin-stack">' + rowsHtml + '</div>' +
    (discHtml ? '<h2 style="font-size: var(--fs-h3); margin-top: var(--sp-40)">Краткое расписание в карточках спорта</h2><div class="admin-stack">' + discHtml + '</div>' : '');
  }

  function renderEventsTab() {
    var rowsHtml = state.events.map(function (ev) {
      var stOpts = [
        ['soon', 'Скоро'],
        ['tbd', 'Дата уточняется'],
        ['done', 'Состоялось']
      ].map(function (p) {
        return '<option value="' + p[0] + '"' + (ev.status === p[0] ? ' selected' : '') + '>' + p[1] + '</option>';
      }).join('');
      return '<div class="card admin-row-card">' +
        '<form class="admin-grid-form" data-update-event="' + ev.id + '">' +
          '<div class="field"><label>Название</label><input class="input" name="title" required value="' + esc(ev.title) + '"></div>' +
          '<div class="field"><label>Дисциплина</label><input class="input" name="discipline" required value="' + esc(ev.discipline) + '"></div>' +
          '<div class="field"><label>Дата (ДД.ММ.ГГГГ)</label><input class="input" name="event_date" value="' + esc(ev.event_date || '') + '"></div>' +
          '<div class="field"><label>Место</label><input class="input" name="place" value="' + esc(ev.place || '') + '"></div>' +
          '<div class="field"><label>Статус</label><select class="select" name="status">' + stOpts + '</select></div>' +
          '<div class="field"><label>Результат</label><input class="input" name="result" value="' + esc(ev.result || '') + '"></div>' +
          '<div class="field"><label>Порядок</label><input class="input" name="sort" type="number" value="' + esc(ev.sort || 0) + '"></div>' +
          '<div class="field admin-row-card__btns"><button class="btn btn--primary" type="submit">' + svg('check') + ' Сохранить</button></div>' +
        '</form>' +
        '<div class="admin-delete-inline"><button class="btn btn--danger" type="button" data-delete-event="' + ev.id + '">' + svg('trash') + ' Удалить</button></div>' +
      '</div>';
    }).join('');

    return '<div class="card admin-panel">' +
      '<h2 style="font-size: var(--fs-h3)">Добавить событие или турнир</h2>' +
      '<form id="sbAddEvent" class="admin-grid-form">' +
        '<div class="field"><label>Название</label><input class="input" name="title" required placeholder="Спартакиада · волейбол"></div>' +
        '<div class="field"><label>Дисциплина</label><input class="input" name="discipline" required placeholder="волейбол"></div>' +
        '<div class="field"><label>Дата</label><input class="input" name="event_date" placeholder="15.11.2026"></div>' +
        '<div class="field"><label>Место</label><input class="input" name="place" placeholder="Спортзал ЮУТУ"></div>' +
        '<div class="field"><label>Статус</label><select class="select" name="status"><option value="soon">Скоро</option><option value="tbd">Дата уточняется</option><option value="done">Состоялось</option></select></div>' +
        '<div class="field"><label>Результат</label><input class="input" name="result" placeholder="1 место — М-103"></div>' +
        '<div class="field"><label>Порядок</label><input class="input" name="sort" type="number" value="' + (state.events.length + 1) + '"></div>' +
        '<div class="field admin-grid-form__submit"><button class="btn btn--primary" type="submit">' + svg('plus') + ' Добавить событие</button></div>' +
      '</form>' +
    '</div>' +
    '<h2 style="font-size: var(--fs-h3); margin-top: var(--sp-32)">События в календаре</h2>' +
    '<div class="admin-stack">' + rowsHtml + '</div>';
  }

  function renderLeadersTab() {
    var html = state.leaders.map(function (l) {
      return '<form class="card admin-grid-form" data-update-leader="' + l.id + '">' +
        '<div class="field"><label>ФИО руководителя</label><input class="input" name="name" required value="' + esc(l.name) + '"></div>' +
        '<div class="field"><label>Должность</label><input class="input" name="role" required value="' + esc(l.role) + '"></div>' +
        '<div class="field"><label>Ссылка на фото (URL) или файл в static/assets/leaders/</label><input class="input" name="photo" value="' + esc(l.photo || '') + '" placeholder="https://... или vasiliev.jpg"></div>' +
        '<div class="field admin-grid-form__submit"><button class="btn btn--primary" type="submit">' + svg('check') + ' Сохранить</button></div>' +
      '</form>';
    }).join('') || '<p class="section__lead">Выполните обновлённый scripts/supabase_schema.sql в Supabase SQL Editor, чтобы управлять карточками руководителей в облаке.</p>';
    return '<div class="admin-stack">' + html + '</div>';
  }

  function renderAccessTab() {
    return '<div class="card admin-panel">' +
      '<h2 style="font-size: var(--fs-h3)">Как выдать доступ тренеру или помощнику (облако Supabase)</h2>' +
      '<ol class="brand-list" style="margin-top: var(--sp-16)">' +
        '<li>Откройте проект клуба в панели <a href="https://supabase.com/dashboard/project/zvoenupgvmtulfkgwzyf/auth/users" target="_blank" rel="noopener">Supabase → Authentication → Users</a>.</li>' +
        '<li>Нажмите <b>Add user → Create new user</b>, укажите Email и пароль для человека, которому нужен доступ к расписанию.</li>' +
        '<li>Готово: этот пользователь сможет зайти на страницу <code>/admin/</code> и менять расписание тренировок и события без доступа к коду репозитория.</li>' +
        '<li>Чтобы закрыть доступ — удалите или заблокируйте пользователя в том же разделе Users.</li>' +
      '</ol>' +
    '</div>';
  }

  function render() {
    if (!state.session || !state.session.access_token) {
      renderLogin();
      return;
    }
    var email = (state.session.user && state.session.user.email) || 'организатор';
    var body = state.tab === 'events' ? renderEventsTab()
             : state.tab === 'leaders' ? renderLeadersTab()
             : state.tab === 'access' ? renderAccessTab()
             : renderTrainingsTab();

    mount.innerHTML = renderNotice() +
      '<div class="admin-topbar">' +
        '<div>' +
          '<p class="overline" style="margin-bottom: var(--sp-4)">Облачная панель · Supabase</p>' +
          '<h1 id="admin-title" style="font-size: var(--fs-h2); margin-bottom: var(--sp-4)">Редактирование расписания</h1>' +
          '<p class="field__hint" style="margin:0">Вы вошли как <b>' + esc(email) + '</b></p>' +
        '</div>' +
        '<div class="admin-topbar__actions">' +
          '<a class="btn btn--secondary" href="/ssc-husky/schedule/">Открыть календарь →</a>' +
          '<button class="btn btn--danger" type="button" id="sbLogoutBtn">Выйти</button>' +
        '</div>' +
      '</div>' +
      '<nav class="chips admin-tabs" aria-label="Разделы облачной панели">' +
        '<button class="chip ' + (state.tab === 'trainings' ? 'chip--active' : '') + '" type="button" data-sb-tab="trainings">' + svg('clock') + ' Расписание секций (' + state.trainings.length + ')</button>' +
        '<button class="chip ' + (state.tab === 'events' ? 'chip--active' : '') + '" type="button" data-sb-tab="events">' + svg('calendar') + ' События (' + state.events.length + ')</button>' +
        '<button class="chip ' + (state.tab === 'leaders' ? 'chip--active' : '') + '" type="button" data-sb-tab="leaders">' + svg('user') + ' Руководители</button>' +
        '<button class="chip ' + (state.tab === 'access' ? 'chip--active' : '') + '" type="button" data-sb-tab="access">' + svg('shield') + ' Доступ</button>' +
      '</nav>' + body;

    bindHandlers();
  }

  function bindHandlers() {
    var logoutBtn = document.getElementById('sbLogoutBtn');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', function () {
        saveSession(null);
        state.flash = { type: 'ok', text: 'Вы вышли из облачной панели.' };
        render();
      });
    }

    mount.querySelectorAll('[data-sb-tab]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.tab = btn.getAttribute('data-sb-tab');
        state.flash = null;
        render();
      });
    });

    var addTr = document.getElementById('sbAddTraining');
    if (addTr) {
      addTr.addEventListener('submit', function (e) {
        e.preventDefault();
        var fd = new FormData(addTr);
        api('/rest/v1/trainings', {
          method: 'POST',
          prefer: 'return=minimal',
          body: {
            day_of_week: fd.get('day_of_week'),
            time_slot: fd.get('time_slot').trim(),
            discipline: fd.get('discipline').trim(),
            place: fd.get('place').trim(),
            coach: fd.get('coach').trim(),
            note: fd.get('note').trim(),
            sort: parseInt(fd.get('sort'), 10) || 0
          }
        }).then(function () {
          state.flash = { type: 'ok', text: 'Тренировка добавлена в облачную БД.' };
          loadAllData();
        }).catch(onErr);
      });
    }

    mount.querySelectorAll('[data-update-training]').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var id = form.getAttribute('data-update-training');
        var fd = new FormData(form);
        api('/rest/v1/trainings?id=eq.' + id, {
          method: 'PATCH',
          prefer: 'return=minimal',
          body: {
            day_of_week: fd.get('day_of_week'),
            time_slot: fd.get('time_slot').trim(),
            discipline: fd.get('discipline').trim(),
            place: fd.get('place').trim(),
            coach: fd.get('coach').trim(),
            note: fd.get('note').trim(),
            sort: parseInt(fd.get('sort'), 10) || 0
          }
        }).then(function () {
          state.flash = { type: 'ok', text: 'Строка расписания сохранена.' };
          loadAllData();
        }).catch(onErr);
      });
    });

    mount.querySelectorAll('[data-delete-training]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (!confirm('Удалить этот слот расписания?')) return;
        var id = btn.getAttribute('data-delete-training');
        api('/rest/v1/trainings?id=eq.' + id, { method: 'DELETE' }).then(function () {
          state.flash = { type: 'ok', text: 'Слот расписания удалён.' };
          loadAllData();
        }).catch(onErr);
      });
    });

    mount.querySelectorAll('[data-update-disc]').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var id = form.getAttribute('data-update-disc');
        var fd = new FormData(form);
        api('/rest/v1/disciplines?id=eq.' + id, {
          method: 'PATCH',
          prefer: 'return=minimal',
          body: {
            schedule_note: fd.get('schedule_note').trim(),
            badge: fd.get('badge').trim()
          }
        }).then(function () {
          state.flash = { type: 'ok', text: 'Карточка дисциплины обновлена.' };
          loadAllData();
        }).catch(onErr);
      });
    });

    var addEv = document.getElementById('sbAddEvent');
    if (addEv) {
      addEv.addEventListener('submit', function (e) {
        e.preventDefault();
        var fd = new FormData(addEv);
        api('/rest/v1/events', {
          method: 'POST',
          prefer: 'return=minimal',
          body: {
            title: fd.get('title').trim(),
            discipline: fd.get('discipline').trim(),
            event_date: fd.get('event_date').trim() || null,
            place: fd.get('place').trim() || null,
            status: fd.get('status'),
            result: fd.get('result').trim() || null,
            sort: parseInt(fd.get('sort'), 10) || 0
          }
        }).then(function () {
          state.flash = { type: 'ok', text: 'Событие добавлено в календарь.' };
          loadAllData();
        }).catch(onErr);
      });
    }

    mount.querySelectorAll('[data-update-event]').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var id = form.getAttribute('data-update-event');
        var fd = new FormData(form);
        api('/rest/v1/events?id=eq.' + id, {
          method: 'PATCH',
          prefer: 'return=minimal',
          body: {
            title: fd.get('title').trim(),
            discipline: fd.get('discipline').trim(),
            event_date: fd.get('event_date').trim() || null,
            place: fd.get('place').trim() || null,
            status: fd.get('status'),
            result: fd.get('result').trim() || null,
            sort: parseInt(fd.get('sort'), 10) || 0
          }
        }).then(function () {
          state.flash = { type: 'ok', text: 'Событие календаря сохранено.' };
          loadAllData();
        }).catch(onErr);
      });
    });

    mount.querySelectorAll('[data-delete-event]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (!confirm('Удалить это событие из календаря?')) return;
        var id = btn.getAttribute('data-delete-event');
        api('/rest/v1/events?id=eq.' + id, { method: 'DELETE' }).then(function () {
          state.flash = { type: 'ok', text: 'Событие удалено.' };
          loadAllData();
        }).catch(onErr);
      });
    });

    mount.querySelectorAll('[data-update-leader]').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var id = form.getAttribute('data-update-leader');
        var fd = new FormData(form);
        api('/rest/v1/leaders?id=eq.' + id, {
          method: 'PATCH',
          prefer: 'return=minimal',
          body: {
            name: fd.get('name').trim(),
            role: fd.get('role').trim(),
            photo: fd.get('photo').trim()
          }
        }).then(function () {
          state.flash = { type: 'ok', text: 'Карточка руководителя обновлена.' };
          loadAllData();
        }).catch(onErr);
      });
    });
  }

  function onErr(err) {
    state.flash = { type: 'error', text: 'Ошибка сохранения: ' + (err && err.message ? err.message : 'проверьте права RLS в Supabase') };
    render();
  }

  if (state.session && state.session.access_token) {
    loadAllData();
  } else {
    render();
  }
})();
