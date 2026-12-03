/* ============================================================
   ССК «ХАСКИ» — единый скрипт сайта (app.js)
   1) тема тёмная ↔ светлая
   2) reveal-секции при скролле
   3) счётчики достижений
   4) чипы-фильтры разделов и расписания
   5) главная «Пролёт карточек»: оптимизированный 3D-полёт,
      пауза (кнопка ⏸ / фокус с клавиатуры / тап по сцене /
      вне экрана / скрытая вкладка) + WAAPI-страховка
   6) адаптивное мобильное и планшетное меню
   ============================================================ */
(function () {
  'use strict';
  var root = document.documentElement;
  var body = document.body;
  root.classList.add('js');

  var rmQuery = window.matchMedia
    ? window.matchMedia('(prefers-reduced-motion: reduce)')
    : { matches: false };
  var forceFly = false;
  try { forceFly = new URLSearchParams(location.search).has('flight'); } catch (e) {}

  function readingEnabled() {
    return root.dataset.readingMode === 'on';
  }

  function canFly() {
    return !readingEnabled() && (!rmQuery.matches || forceFly);
  }

  function motionDisabled() {
    return readingEnabled() || rmQuery.matches;
  }

  var readingBar = document.getElementById('readingBar');
  if (readingBar) {
    var readingToggle = document.getElementById('readingToggle');
    var readingSettings = document.getElementById('readingSettings');
    var readingSize = document.getElementById('readingSize');
    var readingContrast = document.getElementById('readingContrast');

    function saveReadingPreference(key, value) {
      try { localStorage.setItem('husky-reading-' + key, value); } catch (e) {}
    }

    function renderReadingSettings() {
      readingToggle.setAttribute('aria-pressed', String(readingEnabled()));
      readingSettings.hidden = !readingEnabled();
    }

    readingSize.value = root.dataset.readingSize || '150';
    readingContrast.value = root.dataset.readingContrast || 'light';
    renderReadingSettings();
    readingBar.hidden = false;

    readingToggle.addEventListener('click', function () {
      if (readingEnabled()) delete root.dataset.readingMode;
      else root.dataset.readingMode = 'on';
      saveReadingPreference('mode', readingEnabled() ? '1' : '0');
      renderReadingSettings();
      document.dispatchEvent(new Event('husky:reading-mode'));
    });

    readingSize.addEventListener('change', function () {
      root.dataset.readingSize = readingSize.value;
      saveReadingPreference('size', readingSize.value);
    });

    readingContrast.addEventListener('change', function () {
      root.dataset.readingContrast = readingContrast.value;
      saveReadingPreference('contrast', readingContrast.value);
    });
  }

  function setIconUse(container, iconId) {
    if (!container) return;
    container.innerHTML =
      '<svg class="svg-icon" width="24" height="24" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' +
      '<use href="#i-' + iconId + '"></use></svg>';
  }

  /* ---------- 1. Тема ---------- */
  var themeBtn = document.getElementById('themeToggle');
  try {
    var saved = localStorage.getItem('husky-theme');
    if (saved === 'light' || saved === 'dark') {
      root.classList.toggle('theme-light', saved === 'light');
    }
  } catch (e) {}

  if (themeBtn) {
    themeBtn.setAttribute('aria-pressed', String(root.classList.contains('theme-light')));
    themeBtn.addEventListener('click', function () {
      var light = root.classList.toggle('theme-light');
      themeBtn.setAttribute('aria-pressed', String(light));
      try { localStorage.setItem('husky-theme', light ? 'light' : 'dark'); } catch (e) {}
    });
  }

  /* ---------- 2. Reveal-секции ---------- */
  var reveals = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window && !motionDisabled()) {
    var revealIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          en.target.classList.add('is-visible');
          revealIO.unobserve(en.target);
        }
      });
    }, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' });
    reveals.forEach(function (s) { revealIO.observe(s); });
  } else {
    reveals.forEach(function (s) { s.classList.add('is-visible'); });
  }

  /* ---------- 3. Счётчики достижений ---------- */
  var counted = typeof WeakSet === 'function' ? new WeakSet() : null;
  function runCounter(el) {
    if (counted) {
      if (counted.has(el)) return;
      counted.add(el);
    } else if (el.dataset.counted) {
      return;
    } else {
      el.dataset.counted = '1';
    }
    var target = parseInt(el.getAttribute('data-counter') || el.getAttribute('data-count'), 10);
    if (isNaN(target)) return;
    var suffix = el.getAttribute('data-suffix') || '';
    var t0 = performance.now(), dur = 1100;
    (function tick(t) {
      if (motionDisabled()) { el.textContent = target + suffix; return; }
      var p = Math.min(1, (t - t0) / dur), eased = 1 - Math.pow(1 - p, 3);
      el.textContent = Math.round(target * eased) + (p === 1 ? suffix : '');
      if (p < 1) requestAnimationFrame(tick);
    })(t0);
  }

  var counterNodes = document.querySelectorAll('[data-counter], .stat__num[data-count]');
  if ('IntersectionObserver' in window && counterNodes.length && !motionDisabled()) {
    var numIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          runCounter(en.target);
          numIO.unobserve(en.target);
        }
      });
    }, { threshold: 0.35 });
    counterNodes.forEach(function (n) { numIO.observe(n); });
  } else {
    counterNodes.forEach(runCounter);
  }
  document.addEventListener('husky:reading-mode', function () {
    if (readingEnabled()) counterNodes.forEach(runCounter);
  });

  /* ---------- 4. Чипы-фильтры секций ---------- */
  function applyFilterGroup(filterGroup, filterValue) {
    var targetSel = filterGroup.getAttribute('data-filter-target');
    var scope = targetSel ? document.querySelector(targetSel) : document;
    if (!scope) return;
    scope.querySelectorAll('[data-status]').forEach(function (item) {
      var show = filterValue === 'all' || item.getAttribute('data-status') === filterValue;
      item.style.display = show ? '' : 'none';
      item.hidden = !show;
    });
  }

  document.querySelectorAll('[data-filter-group]').forEach(function (filterGroup) {
    filterGroup.querySelectorAll('[data-filter]').forEach(function (c) {
      c.setAttribute('aria-pressed', String(c.classList.contains('chip--active')));
    });
    filterGroup.addEventListener('click', function (e) {
      var chip = e.target.closest('[data-filter]');
      if (!chip) return;
      var f = chip.getAttribute('data-filter');
      filterGroup.setAttribute('data-active-filter', f);
      filterGroup.querySelectorAll('[data-filter]').forEach(function (c) {
        var active = c === chip;
        c.classList.toggle('chip--active', active);
        c.setAttribute('aria-pressed', String(active));
      });
      applyFilterGroup(filterGroup, f);
    });
  });

  window.huskyReapplyFilters = function () {
    document.querySelectorAll('[data-filter-group]').forEach(function (fg) {
      var active = fg.querySelector('.chip--active[data-filter]');
      if (active) applyFilterGroup(fg, active.getAttribute('data-filter'));
    });
  };

  /* ---------- 5. Главная: 3D-пролёт карточек (оптимизированный) ---------- */
  var deck = document.getElementById('deck');
  var stage = document.getElementById('deckStage');
  var pauseBtn = document.getElementById('flightPause');

  var flight = { mode: 'css', anims: [] };
  flight.sync = function () {
    if (this.mode !== 'waapi') return;
    var frozen = body.classList.contains('deck--paused') || body.classList.contains('deck--idle');
    this.anims.forEach(function (a) {
      try {
        if (frozen && a.playState === 'running') a.pause();
        else if (!frozen && a.playState === 'paused') a.play();
      } catch (err) {}
    });
  };

  if (deck && stage && pauseBtn) {
    var state = { user: false, idle: false, kbd: false, touch: false, hiddenTab: document.hidden };
    var glyph = document.getElementById('flightGlyph');
    var label = document.getElementById('flightLabel');

    function fitDeckToViewport() {
      deck.style.setProperty('--header-h', deck.offsetTop + 'px');
    }

    fitDeckToViewport();
    if ('ResizeObserver' in window) {
      var headerObserver = new ResizeObserver(fitDeckToViewport);
      headerObserver.observe(document.querySelector('.header'));
      if (readingBar) headerObserver.observe(readingBar);
    }

    function applyFlightPause() {
      var anyPause = state.user || state.kbd || state.touch || state.hiddenTab;
      body.classList.toggle('deck--paused', anyPause);
      body.classList.toggle('deck--idle', state.idle);
      pauseBtn.setAttribute('aria-pressed', String(state.user));
      setIconUse(glyph, state.user ? 'play' : 'pause');
      if (label) label.textContent = state.user ? 'Продолжить полёт карточек' : 'Остановить полёт карточек';
      pauseBtn.title = state.user ? 'Продолжить полёт' : 'Остановить полёт';
      flight.sync();
    }

    document.addEventListener('focusin', function (e) {
      if (!canFly()) return;
      var panel = e.target.closest && e.target.closest('.fcard__panel');
      if (!panel || panel.dataset.flyFocus) return;
      var visible = true;
      try { visible = e.target.matches(':focus-visible'); } catch (err) { visible = true; }
      if (!visible) return;
      panel.dataset.flyFocus = '1';
      panel.style.animationDelay = '-3.07s';
      state.kbd = true;
      applyFlightPause();
    });

    document.addEventListener('focusout', function (e) {
      var panel = e.target.closest && e.target.closest('.fcard__panel');
      if (!panel || !panel.dataset.flyFocus) return;
      delete panel.dataset.flyFocus;
      panel.style.animationDelay = '';
      state.kbd = false;
      applyFlightPause();
    });

    pauseBtn.addEventListener('click', function () {
      state.user = !state.user;
      applyFlightPause();
    });

    if (window.matchMedia && !window.matchMedia('(hover: hover)').matches) {
      stage.addEventListener('pointerdown', function (e) {
        if (!canFly() || e.target.closest('.fcard__panel')) return;
        state.touch = !state.touch;
        applyFlightPause();
      }, { passive: true });
    }

    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          state.idle = !en.isIntersecting;
          applyFlightPause();
        });
      }, { threshold: 0.05 }).observe(deck);
    }

    document.addEventListener('visibilitychange', function () {
      state.hiddenTab = document.hidden;
      applyFlightPause();
    });

    /* WAAPI-страховка на случай, если браузер не стартовал CSS-анимацию */
    var panels = stage.querySelectorAll('.fcard__panel');
    var FLY_DURATION = 19200;
    var FLY_STEP = 3200;
    var FLY_DELAY0 = 350;
    var FLY_KEYFRAMES = [
      { offset: 0,     zIndex: 1,  opacity: 0,   transform: 'perspective(1400px) translate3d(0, 118%, 0) rotateX(16deg) scale(.84)' },
      { offset: 0.005, zIndex: 70, opacity: 0,   transform: 'perspective(1400px) translate3d(0, 118%, 0) rotateX(16deg) scale(.84)', easing: 'cubic-bezier(.16,.8,.32,1)' },
      { offset: 0.04,  zIndex: 70, opacity: .92 },
      { offset: 0.16,  zIndex: 60, opacity: 1,   transform: 'perspective(1400px) translate3d(0, 0, 0) rotateX(0deg) scale(1)', easing: 'linear' },
      { offset: 0.28,  zIndex: 52, opacity: .9,  transform: 'perspective(1400px) translate3d(0, -5%, 0) rotateX(0deg) scale(.97)' },
      { offset: 0.46,  zIndex: 41, opacity: .6,  transform: 'perspective(1400px) translate3d(0, -24%, 0) rotateX(-3deg) scale(.93)' },
      { offset: 0.64,  zIndex: 30, opacity: .25, transform: 'perspective(1400px) translate3d(0, -60%, 0) rotateX(-6deg) scale(.9)' },
      { offset: 0.74,  zIndex: 20, opacity: .04, transform: 'perspective(1400px) translate3d(0, -105%, 0) rotateX(-10deg) scale(.87)' },
      { offset: 0.80,  zIndex: 1,  opacity: 0,   transform: 'perspective(1400px) translate3d(0, -140%, 0) rotateX(-14deg) scale(.85)' },
      { offset: 1,     zIndex: 1,  opacity: 0,   transform: 'perspective(1400px) translate3d(0, -140%, 0) rotateX(-14deg) scale(.85)' }
    ];

    function flightAlive() {
      try {
        if (!Element.prototype.getAnimations) return true;
        var probe = panels[0];
        if (!probe) return true;
        return probe.getAnimations().some(function (a) {
          var hasName = typeof a.animationName === 'string' && a.animationName !== '' && a.animationName !== 'none';
          var isWaapi = !!(a.effect && typeof a.effect.getKeyframes === 'function' && a.effect.getKeyframes().length > 1);
          return hasName || isWaapi;
        });
      } catch (e) { return true; }
    }

    function startWaapiFlight() {
      try {
        Array.prototype.forEach.call(panels, function (panel, i) {
          panel.style.animation = 'none';
          panel.style.visibility = 'visible';
          var anim = panel.animate(FLY_KEYFRAMES, {
            duration: FLY_DURATION,
            delay: FLY_DELAY0 + i * FLY_STEP,
            iterations: Infinity,
            fill: 'both'
          });
          flight.anims.push(anim);
        });
        flight.mode = 'waapi';
        flight.sync();
        return flight.anims.length > 0;
      } catch (e) { return false; }
    }

    function stopWaapiFlight() {
      flight.anims.forEach(function (anim) { anim.cancel(); });
      flight.anims.length = 0;
      flight.mode = 'css';
      panels.forEach(function (panel) {
        panel.style.animation = '';
        panel.style.visibility = '';
      });
    }

    function ensureFlight() {
      if (!canFly() || state.idle || flightAlive()) return;
      if (!panels.length || typeof panels[0].animate !== 'function' || !startWaapiFlight()) {
        stopWaapiFlight();
        deck.classList.remove('deck--fly');
        body.classList.remove('js');
      }
    }

    var flightCheck;
    function syncFlight() {
      var enabled = canFly();
      body.classList.toggle('js', enabled);
      deck.classList.toggle('deck--fly', enabled);
      clearTimeout(flightCheck);
      if (enabled) flightCheck = setTimeout(ensureFlight, 1200);
      else stopWaapiFlight();
    }

    try { rmQuery.addEventListener('change', syncFlight); }
    catch (e) { try { rmQuery.addListener(syncFlight); } catch (e2) {} }
    document.addEventListener('husky:reading-mode', syncFlight);
    syncFlight();
  }

  /* ---------- 6. Мобильное и планшетное меню-бургер ---------- */
  var burger = document.querySelector('.burger');
  var nav = document.querySelector('.nav');
  if (burger && nav) {
    var burgerGlyph = burger.querySelector('.burger__glyph') || burger;
    var setMenu = function (open) {
      body.classList.toggle('nav-open', open);
      burger.setAttribute('aria-expanded', String(open));
      if (burger.querySelector('.burger__glyph')) {
        setIconUse(burgerGlyph, open ? 'close' : 'menu');
      }
    };

    burger.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = !body.classList.contains('nav-open');
      setMenu(open);
      if (open && e.detail === 0) nav.querySelector('a').focus();
    });

    nav.addEventListener('click', function (e) {
      if (e.target.closest('a')) setMenu(false);
    });

    document.addEventListener('click', function (e) {
      if (!body.classList.contains('nav-open')) return;
      if (!nav.contains(e.target) && !burger.contains(e.target)) {
        setMenu(false);
      }
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && body.classList.contains('nav-open')) {
        setMenu(false);
        burger.focus();
      }
    });

    window.addEventListener('resize', function () {
      if (window.innerWidth >= 960 && body.classList.contains('nav-open')) {
        setMenu(false);
      }
    }, { passive: true });
  }

  var success = document.getElementById('joinSuccess');
  if (success) success.focus();
})();
