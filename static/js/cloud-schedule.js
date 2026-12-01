// ============================================================
// Живая подгрузка расписания, событий и карточек с Supabase
// Активна на статической сборке (GitHub Pages: html[data-static="1"]),
// чтобы изменения из облачной админки появлялись на сайте мгновенно.
// В локальном Flask-режиме источником правды остаётся SQLite.
// ============================================================
(function () {
  'use strict';
  if (!document.documentElement.hasAttribute('data-static') || typeof fetch !== 'function') return;

  var SUPABASE_URL = 'https://zvoenupgvmtulfkgwzyf.supabase.co';
  var ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inp2b2VudXBndm10dWxma2d3enlmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTUwODgwNDQsImV4cCI6MjExMDY2NDA0NH0.rGtJNX9Wgucf4ugnTQVyUUBbXNh3_VvhuIlUWYP_FSs';

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function svgUse(id, cls) {
    return '<svg class="' + (cls || 'svg-icon svg-inline') + '" width="24" height="24" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><use href="#i-' + id + '"></use></svg>';
  }

  function getJson(tableAndQuery) {
    return fetch(SUPABASE_URL + '/rest/v1/' + tableAndQuery, {
      headers: {
        'apikey': ANON_KEY,
        'Authorization': 'Bearer ' + ANON_KEY
      }
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    });
  }

  // Подсветка кнопки «Редактировать расписание», если открыта сессия Supabase Auth
  try {
    var editLink = document.getElementById('editScheduleLink');
    var rawAuth = localStorage.getItem('husky-sb-auth');
    if (editLink && rawAuth) {
      var parsed = JSON.parse(rawAuth);
      if (parsed && parsed.access_token) {
        var span = editLink.querySelector('span');
        if (span) span.textContent = 'Редактировать расписание';
      }
    }
  } catch (e) {}

  // 1) Еженедельное расписание тренировок на /schedule/
  var trainingsBody = document.getElementById('trainingsBody');
  if (trainingsBody) {
    getJson('trainings?select=*&order=sort.asc,id.asc').then(function (rows) {
      if (!Array.isArray(rows) || !rows.length) return;
      trainingsBody.innerHTML = rows.map(function (t) {
        var noteCell = t.note
          ? '<span class="schedule-note">' + esc(t.note) + '</span>'
          : '<span class="badge badge--win">по расписанию</span>';
        return '<tr data-status="' + esc(t.discipline) + '">' +
          '<td><b class="schedule-day">' + esc(t.day_of_week) + '</b></td>' +
          '<td class="schedule-time">' + svgUse('clock') + ' ' + esc(t.time_slot) + '</td>' +
          '<td><span class="badge">' + esc(t.discipline) + '</span></td>' +
          '<td>' + svgUse('pin') + ' ' + esc(t.place) + '</td>' +
          '<td>' + esc(t.coach || '—') + '</td>' +
          '<td>' + noteCell + '</td>' +
          '</tr>';
      }).join('');

      var filterBar = document.getElementById('trainingFilters');
      if (filterBar) {
        var seen = {};
        var discs = [];
        rows.forEach(function (r) {
          if (r.discipline && !seen[r.discipline]) {
            seen[r.discipline] = true;
            discs.push(r.discipline);
          }
        });
        discs.sort();
        filterBar.innerHTML = '<button class="chip chip--active" type="button" data-filter="all">Все секции</button>' +
          discs.map(function (d) {
            return '<button class="chip" type="button" data-filter="' + esc(d) + '">' + esc(d) + '</button>';
          }).join('');
      }
    }).catch(function () { /* используем статическую разметку при оффлайне */ });
  }

  // 2) Турниры и события сезона на /schedule/
  var eventsList = document.getElementById('eventsList');
  if (eventsList) {
    getJson('events?select=*&order=sort.asc,id.asc').then(function (rows) {
      if (!Array.isArray(rows) || !rows.length) return;
      rows.sort(function (a, b) {
        var aNull = a.event_date ? 0 : 1;
        var bNull = b.event_date ? 0 : 1;
        if (aNull !== bNull) return aNull - bNull;
        return (a.sort || 0) - (b.sort || 0);
      });
      eventsList.innerHTML = rows.map(function (e) {
        var parts = e.event_date ? String(e.event_date).split('.') : [];
        var day = parts[0] || '?';
        var month = parts[1] || 'уточняется';
        var badge = e.status === 'done'
          ? '<span class="badge badge--win">состоялось</span>'
          : (e.status === 'soon'
            ? '<span class="badge badge--live">скоро</span>'
            : '<span class="badge badge--warn">дата уточняется</span>');
        var meta = esc(e.discipline) + (e.place ? ' · ' + esc(e.place) : '');
        var res = e.result ? '<p class="event__meta"><b>' + esc(e.result) + '</b></p>' : '';
        return '<li class="event" data-status="' + esc(e.status) + '">' +
          '<div class="event__day"' + (!e.event_date ? ' aria-hidden="true"' : '') + '>' +
            esc(day) + '<span class="event__month">' + esc(month) + '</span>' +
          '</div>' +
          '<div class="event__body">' +
            '<h3 style="font-size: var(--fs-h3); margin-bottom: var(--sp-4)">' + esc(e.title) + '</h3>' +
            '<p class="event__meta">' + meta + '</p>' + res +
          '</div>' + badge +
          '</li>';
      }).join('');
    }).catch(function () {});
  }

  // 3) Краткие пометки расписания на странице /sport/
  var sportCards = document.getElementById('sportCards');
  if (sportCards) {
    getJson('disciplines?select=slug,schedule_note,badge&order=sort.asc').then(function (rows) {
      if (!Array.isArray(rows)) return;
      rows.forEach(function (d) {
        var card = sportCards.querySelector('[data-discipline-slug="' + d.slug + '"]');
        if (!card) return;
        var noteSpan = card.querySelector('[data-schedule-note] span');
        if (noteSpan && d.schedule_note) noteSpan.textContent = d.schedule_note;
        var badgeEl = card.querySelector('.badge');
        if (badgeEl && d.badge) badgeEl.textContent = d.badge;
      });
    }).catch(function () {});
  }

  // 4) Фотографии руководителей на странице /about/
  var leadersGrid = document.getElementById('leadersGrid');
  if (leadersGrid) {
    getJson('leaders?select=*&order=sort.asc,id.asc').then(function (rows) {
      if (!Array.isArray(rows) || !rows.length) return;
      rows.forEach(function (l) {
        if (!l.photo) return;
        var card = leadersGrid.querySelector('[data-leader-slug="' + l.slug + '"]');
        if (!card) return;
        var media = card.querySelector('.leader-card__media');
        var src = /^https?:\/\//.test(l.photo) || l.photo.charAt(0) === '/'
          ? l.photo
          : '/ssc-husky/static/assets/leaders/' + l.photo;
        if (media) {
          media.innerHTML = '<img class="leader-card__photo" src="' + esc(src) + '" alt="Фотография: ' + esc(l.name) + '" width="280" height="320" loading="lazy">';
        }
      });
    }).catch(function () {});
  }
})();
