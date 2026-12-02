// Заявки со статического демо (GitHub Pages) пишутся напрямую в облачную БД Supabase.
// В локальном Flask-режиме форма отправляется штатным POST в SQLite (+ фоном дублируется в облако).
(function () {
  'use strict';
  var form = document.getElementById('joinForm');
  if (!form || typeof fetch !== 'function') return;

  var isStatic = document.documentElement.hasAttribute('data-static');
  var ENDPOINT = 'https://zvoenupgvmtulfkgwzyf.supabase.co/rest/v1/applications';
  var ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inp2b2VudXBndm10dWxma2d3enlmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTUwODgwNDQsImV4cCI6MjExMDY2NDA0NH0.rGtJNX9Wgucf4ugnTQVyUUBbXNh3_VvhuIlUWYP_FSs';

  function showFormError(msg) {
    var old = form.parentNode.querySelector('.notice--error');
    if (old) old.parentNode.removeChild(old);
    var div = document.createElement('div');
    div.className = 'notice notice--error';
    div.setAttribute('role', 'alert');
    div.innerHTML = msg;
    form.parentNode.insertBefore(div, form);
  }

  form.addEventListener('submit', function (e) {
    var checked = form.querySelector('input[name="discipline"]:checked');
    var payload = {
      name: (form.elements['name'] ? form.elements['name'].value : '').trim(),
      group_name: (form.elements['group'] ? form.elements['group'].value : '').trim(),
      discipline: checked ? checked.value : 'Другое',
      contact: (form.elements['contact'] ? form.elements['contact'].value : '').trim()
    };

    if (!payload.name || !payload.group_name || !payload.contact) {
      e.preventDefault();
      showFormError('<b>Заполните все обязательные поля:</b> имя, группу и контакт для связи.');
      return;
    }

    if (!isStatic) {
      try {
        fetch(ENDPOINT, {
          method: 'POST',
          keepalive: true,
          headers: {
            'apikey': ANON_KEY,
            'Authorization': 'Bearer ' + ANON_KEY,
            'Content-Type': 'application/json',
            'Prefer': 'return=minimal'
          },
          body: JSON.stringify(payload)
        }).catch(function () {});
      } catch (err) {}
      return;
    }

    e.preventDefault();
    var btn = form.querySelector('button[type="submit"]');
    var prevBtnHtml = btn ? btn.innerHTML : '';
    var old = form.parentNode.querySelector('.notice--error');
    if (old) old.parentNode.removeChild(old);

    if (btn) {
      btn.disabled = true;
      btn.textContent = 'Отправляем заявку…';
    }

    var ctrl = typeof AbortController === 'function' ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, 10000) : null;

    fetch(ENDPOINT, {
      method: 'POST',
      signal: ctrl ? ctrl.signal : undefined,
      headers: {
        'apikey': ANON_KEY,
        'Authorization': 'Bearer ' + ANON_KEY,
        'Content-Type': 'application/json',
        'Prefer': 'return=minimal'
      },
      body: JSON.stringify(payload)
    }).then(function (res) {
      if (timer) clearTimeout(timer);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var tpl = document.getElementById('joinSuccessTpl');
      var cta = form.closest('.cta');
      if (tpl && cta) {
        var node = tpl.content.cloneNode(true);
        cta.parentNode.replaceChild(node, cta);
        var box = document.querySelector('.cta[tabindex="-1"]');
        if (box) box.focus();
      }
    }).catch(function () {
      if (timer) clearTimeout(timer);
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = prevBtnHtml;
      }
      showFormError(
        '<b>Заявка не отправлена.</b> Проверьте соединение и попробуйте ещё раз. ' +
        'Либо напишите нам напрямую в ВК: <a href="https://vk.ru/ssc_husky_official" target="_blank" rel="noopener">vk.ru/ssc_husky_official</a>'
      );
    });
  });
})();
