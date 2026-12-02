/* ============================================================
   ССК «ХАСКИ» — основной клиентский скрипт (app.js)
   1) Переключение темы (тёмная ↔ светлая) без мигания
   2) Плавное появление секций (.reveal) при скролле
   3) Анимация счётчиков достижений
   4) Универсальные чипы-фильтры ([data-filter-group])
   5) Интерактивная колода карточек на главной (#deck):
      кнопки ←/→, табы 01–06, пауза/пуск, свайп на смартфонах,
      клавиатура, автопауза при наведении/фокусе/вне экрана/вкладки
   6) Адаптивное мобильное и планшетное меню с закрытием по клику вне и Esc
   ============================================================ */
(function () {
  'use strict';

  var root = document.documentElement;
  var body = document.body;
  root.classList.add('js');

  var reduceMotionQuery = window.matchMedia
    ? window.matchMedia('(prefers-reduced-motion: reduce)')
    : { matches: false };
  var reduceMotion = reduceMotionQuery.matches;

  var forceFly = false;
  try { forceFly = new URLSearchParams(location.search).has('flight'); } catch (e) {}

  function setIconUse(container, iconId) {
    if (!container) return;
    container.innerHTML =
      '<svg class="svg-icon" width="24" height="24" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' +
      '<use href="#i-' + iconId + '"></use></svg>';
  }

  /* ---------- 1. Тема ---------- */
  var themeBtn = document.getElementById('themeToggle');
  try {
    var savedTheme = localStorage.getItem('husky-theme');
    if (savedTheme === 'light' || savedTheme === 'dark') {
      root.classList.toggle('theme-light', savedTheme === 'light');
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
  if ('IntersectionObserver' in window && !reduceMotion) {
    var revealIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          en.target.classList.add('is-visible');
          revealIO.unobserve(en.target);
        }
      });
    }, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' });
    reveals.forEach(function (el) { revealIO.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add('is-visible'); });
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
    if (reduceMotion) {
      el.textContent = target + suffix;
      return;
    }
    var t0 = performance.now();
    var dur = 1000;
    (function tick(now) {
      var p = Math.min(1, (now - t0) / dur);
      var eased = 1 - Math.pow(1 - p, 3);
      el.textContent = Math.round(target * eased) + (p === 1 ? suffix : '');
      if (p < 1) requestAnimationFrame(tick);
    })(t0);
  }

  var counterNodes = document.querySelectorAll('[data-counter], .stat__num[data-count]');
  if ('IntersectionObserver' in window && counterNodes.length) {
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

  /* ---------- 4. Чипы-фильтры секций и таблиц ---------- */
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

  /* ---------- 5. Главная страница: интерактивная колода карточек ---------- */
  var deck = document.getElementById('deck');
  var stage = document.getElementById('deckStage');
  if (deck && stage) {
    var cards = Array.prototype.slice.call(stage.querySelectorAll('.fcard'));
    var dotsWrap = document.getElementById('deckDots');
    var dots = dotsWrap ? Array.prototype.slice.call(dotsWrap.querySelectorAll('[data-deck-goto]')) : [];
    var prevBtn = document.getElementById('deckPrev');
    var nextBtn = document.getElementById('deckNext');
    var pauseBtn = document.getElementById('flightPause');
    var pauseGlyph = document.getElementById('flightGlyph');
    var pauseLabel = document.getElementById('flightLabel');

    var total = cards.length;
    var STEP_MS = 5200;
    var activeIdx = 0;
    var prevIdx = -1;

    var pauseState = {
      user: reduceMotion && !forceFly,
      hover: false,
      focus: false,
      offscreen: false,
      hiddenTab: document.hidden
    };

    var timerId = null;
    var remainingMs = STEP_MS;
    var lastTickTs = 0;

    deck.style.setProperty('--deck-step', STEP_MS + 'ms');

    function isPaused() {
      return pauseState.user || pauseState.hover || pauseState.focus || pauseState.offscreen || pauseState.hiddenTab;
    }

    function updatePauseButton() {
      if (!pauseBtn) return;
      pauseBtn.setAttribute('aria-pressed', String(pauseState.user));
      setIconUse(pauseGlyph, pauseState.user ? 'play' : 'pause');
      var text = pauseState.user ? 'Продолжить автопереключение карточек' : 'Остановить автопереключение карточек';
      if (pauseLabel) pauseLabel.textContent = text;
      pauseBtn.title = pauseState.user ? 'Продолжить автопереключение' : 'Остановить автопереключение';
    }

    function syncTimer(resetProgress) {
      clearTimeout(timerId);
      timerId = null;

      if (resetProgress) {
        remainingMs = STEP_MS;
        /* Перезапускаем CSS-полосу прогресса на активном индикаторе */
        deck.classList.remove('deck--playing');
        void deck.offsetWidth;
      }

      var paused = isPaused();
      deck.classList.toggle('deck--paused', paused);

      if (pauseState.user) {
        deck.classList.remove('deck--playing');
        return;
      }

      deck.classList.add('deck--playing');
      if (paused) return;

      lastTickTs = performance.now();
      timerId = setTimeout(function () {
        remainingMs = STEP_MS;
        goTo((activeIdx + 1) % total, false);
      }, Math.max(120, remainingMs));
    }

    function pauseTimerPreserveRemaining() {
      if (timerId !== null) {
        var elapsed = performance.now() - lastTickTs;
        remainingMs = Math.max(250, remainingMs - elapsed);
        clearTimeout(timerId);
        timerId = null;
      }
      deck.classList.toggle('deck--paused', isPaused());
    }

    function renderDeck() {
      var nextIdx = (activeIdx + 1) % total;
      var afterIdx = (activeIdx + 2) % total;

      cards.forEach(function (card, i) {
        var pos = 'hidden';
        if (i === activeIdx) pos = 'active';
        else if (i === nextIdx) pos = 'next';
        else if (i === afterIdx) pos = 'after';
        else if (i === prevIdx) pos = 'prev';

        card.setAttribute('data-pos', pos);
        var isActive = i === activeIdx;
        card.setAttribute('aria-hidden', String(!isActive));
        var link = card.querySelector('.fcard__panel');
        if (link) {
          link.tabIndex = isActive ? 0 : -1;
        }
      });

      dots.forEach(function (dot, i) {
        var on = i === activeIdx;
        dot.classList.toggle('is-active', on);
        dot.setAttribute('aria-selected', String(on));
      });
    }

    function goTo(index, focusCard) {
      var target = ((index % total) + total) % total;
      if (target !== activeIdx) {
        prevIdx = activeIdx;
        activeIdx = target;
      }
      renderDeck();
      syncTimer(true);
      if (focusCard) {
        var activeLink = cards[activeIdx] && cards[activeIdx].querySelector('.fcard__panel');
        if (activeLink) activeLink.focus({ preventScroll: true });
      }
    }

    if (total > 1) {
      deck.classList.add('deck--ready');
      renderDeck();
      updatePauseButton();
      syncTimer(true);

      if (prevBtn) {
        prevBtn.addEventListener('click', function () { goTo(activeIdx - 1, false); });
      }
      if (nextBtn) {
        nextBtn.addEventListener('click', function () { goTo(activeIdx + 1, false); });
      }
      if (dotsWrap) {
        dotsWrap.addEventListener('click', function (e) {
          var btn = e.target.closest('[data-deck-goto]');
          if (!btn) return;
          var idx = parseInt(btn.getAttribute('data-deck-goto'), 10);
          if (!isNaN(idx)) goTo(idx, false);
        });
      }
      if (pauseBtn) {
        pauseBtn.addEventListener('click', function () {
          pauseState.user = !pauseState.user;
          updatePauseButton();
          syncTimer(pauseState.user);
        });
      }

      /* Автопауза при наведении курсора на карточку (только для мыши/трекпада) */
      if (window.matchMedia && window.matchMedia('(hover: hover)').matches) {
        stage.addEventListener('pointerenter', function () {
          pauseState.hover = true;
          pauseTimerPreserveRemaining();
        });
        stage.addEventListener('pointerleave', function () {
          pauseState.hover = false;
          syncTimer(false);
        });
      }

      /* Автопауза при фокусе с клавиатуры */
      stage.addEventListener('focusin', function () {
        pauseState.focus = true;
        pauseTimerPreserveRemaining();
      });
      stage.addEventListener('focusout', function (e) {
        if (!stage.contains(e.relatedTarget)) {
          pauseState.focus = false;
          syncTimer(false);
        }
      });

      /* Клавиатурная навигация стрелками внутри секции колоды */
      deck.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowLeft') {
          e.preventDefault();
          goTo(activeIdx - 1, false);
        } else if (e.key === 'ArrowRight') {
          e.preventDefault();
          goTo(activeIdx + 1, false);
        }
      });

      /* Свайп влево/вправо на сенсорных экранах (без блокировки вертикального скролла) */
      var touchStartX = 0;
      var touchStartY = 0;
      var trackingTouch = false;
      stage.addEventListener('touchstart', function (e) {
        if (!e.touches || e.touches.length !== 1) return;
        touchStartX = e.touches[0].clientX;
        touchStartY = e.touches[0].clientY;
        trackingTouch = true;
      }, { passive: true });

      stage.addEventListener('touchend', function (e) {
        if (!trackingTouch || !e.changedTouches || !e.changedTouches.length) return;
        trackingTouch = false;
        var dx = e.changedTouches[0].clientX - touchStartX;
        var dy = e.changedTouches[0].clientY - touchStartY;
        if (Math.abs(dx) > 42 && Math.abs(dx) > Math.abs(dy) * 1.25) {
          goTo(dx < 0 ? activeIdx + 1 : activeIdx - 1, false);
        }
      }, { passive: true });

      /* Экономия ресурсов: пауза вне области видимости и в фоновой вкладке */
      if ('IntersectionObserver' in window) {
        new IntersectionObserver(function (entries) {
          entries.forEach(function (en) {
            pauseState.offscreen = !en.isIntersecting;
            if (pauseState.offscreen) pauseTimerPreserveRemaining();
            else syncTimer(false);
          });
        }, { threshold: 0.1 }).observe(deck);
      }

      document.addEventListener('visibilitychange', function () {
        pauseState.hiddenTab = document.hidden;
        if (pauseState.hiddenTab) pauseTimerPreserveRemaining();
        else syncTimer(false);
      });

      var onMotionPrefChange = function () {
        reduceMotion = reduceMotionQuery.matches;
        if (reduceMotion && !forceFly) {
          pauseState.user = true;
          updatePauseButton();
          syncTimer(true);
        }
      };
      try { reduceMotionQuery.addEventListener('change', onMotionPrefChange); }
      catch (e) { try { reduceMotionQuery.addListener(onMotionPrefChange); } catch (e2) {} }
    }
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
      setMenu(!body.classList.contains('nav-open'));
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

  /* Фокус на блоке подтверждения формы записи */
  var success = document.getElementById('joinSuccess');
  if (success) success.focus();
})();
