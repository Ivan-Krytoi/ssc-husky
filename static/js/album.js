/* ============================================================
   ССК «ХАСКИ» — страница «Альбом»: лайтбокс
   1) просмотр крупного кадра с предзагрузкой соседних фото;
   2) навигация ←/→ и свайп влево/вправо на смартфонах;
   3) закрывающие жесты: Esc, клик по фону, кнопка ✕;
   4) возврат фокуса на открывшую карточку.
   ============================================================ */
(function () {
  'use strict';
  var rootBox = document.getElementById('lightbox');
  var grid = document.querySelector('[data-lightbox]');
  if (!rootBox || !grid) return;

  var imgEl    = document.getElementById('lbImg');
  var titleEl  = document.getElementById('lbTitle');
  var catEl    = document.getElementById('lbCat');
  var numEl    = document.getElementById('lbNum');
  var closeBtn = document.getElementById('lbClose');
  var prevBtn  = document.getElementById('lbPrev');
  var nextBtn  = document.getElementById('lbNext');
  var backdrop = rootBox.querySelector('.lightbox__backdrop');

  var opener = null;
  var items = [];
  var idx = 0;

  function visibleCards() {
    var res = [];
    grid.querySelectorAll('.photo-card').forEach(function (card) {
      if (!card.hidden && card.style.display !== 'none') {
        var img = card.querySelector('img');
        var zoom = card.querySelector('.photo-card__zoom');
        if (!img || !zoom) return;
        res.push({
          src: img.getAttribute('src'),
          alt: img.getAttribute('alt') || card.getAttribute('data-title') || '',
          title: card.getAttribute('data-title') || '',
          cat: card.getAttribute('data-cat') || '',
          zoom: zoom
        });
      }
    });
    return res;
  }

  function preloadNeighbor(offset) {
    if (items.length < 2) return;
    var neighbor = items[(idx + offset + items.length) % items.length];
    if (neighbor && neighbor.src) {
      var pre = new Image();
      pre.src = neighbor.src;
    }
  }

  function render() {
    var it = items[idx];
    if (!it) return;
    imgEl.src = it.src;
    imgEl.alt = it.alt;
    titleEl.textContent = it.title;
    catEl.textContent = it.cat;
    numEl.textContent = (idx + 1) + ' / ' + items.length;
    preloadNeighbor(1);
    preloadNeighbor(-1);
  }

  function open(fromZoom) {
    items = visibleCards();
    for (idx = 0; idx < items.length; idx++) {
      if (items[idx].zoom === fromZoom) break;
    }
    if (idx >= items.length) return;
    opener = fromZoom;
    rootBox.hidden = false;
    rootBox.setAttribute('aria-hidden', 'false');
    document.body.classList.add('lb-open');
    render();
    closeBtn.focus();
  }

  function close() {
    rootBox.hidden = true;
    rootBox.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('lb-open');
    imgEl.removeAttribute('src');
    if (opener) {
      opener.focus();
      opener = null;
    }
  }

  function step(dir) {
    if (!items.length) return;
    idx = (idx + dir + items.length) % items.length;
    render();
  }

  grid.addEventListener('click', function (e) {
    var zoom = e.target.closest('.photo-card__zoom');
    if (zoom) open(zoom);
  });

  closeBtn.addEventListener('click', close);
  if (backdrop) backdrop.addEventListener('click', close);
  prevBtn.addEventListener('click', function () { step(-1); });
  nextBtn.addEventListener('click', function () { step(1); });

  document.addEventListener('keydown', function (e) {
    if (rootBox.hidden) return;
    if (e.key === 'Escape') { close(); }
    else if (e.key === 'ArrowLeft') { step(-1); e.preventDefault(); }
    else if (e.key === 'ArrowRight') { step(1); e.preventDefault(); }
  });

  /* Свайп влево/вправо в лайтбоксе на мобильных устройствах */
  var touchX = 0;
  var touchY = 0;
  rootBox.addEventListener('touchstart', function (e) {
    if (!e.touches || e.touches.length !== 1) return;
    touchX = e.touches[0].clientX;
    touchY = e.touches[0].clientY;
  }, { passive: true });

  rootBox.addEventListener('touchend', function (e) {
    if (!e.changedTouches || !e.changedTouches.length) return;
    var dx = e.changedTouches[0].clientX - touchX;
    var dy = e.changedTouches[0].clientY - touchY;
    if (Math.abs(dx) > 44 && Math.abs(dx) > Math.abs(dy) * 1.2) {
      step(dx < 0 ? 1 : -1);
    }
  }, { passive: true });
})();
