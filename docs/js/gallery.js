(function () {
  'use strict';
  const SOURCE = 'data/gallery.yml';
  const MIN_TILE = 220;
  const GAP = 16;
  const MAX_COLS = 6;

  const section = document.getElementById('gallery');
  const box = section.querySelector('details');
  const row = document.getElementById('gallery-row');
  const pager = document.getElementById('gallery-pager');
  const label = document.getElementById('gallery-page');
  const prev = document.getElementById('gallery-prev');
  const next = document.getElementById('gallery-next');

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  };

  function youtubeId(url) {
    const m = /^https?:\/\/(?:www\.|m\.)?(?:youtube\.com\/(?:watch\?(?:[^#]*&)?v=|embed\/|shorts\/)|youtu\.be\/)([\w-]{11})(?![\w-])/.exec(url || '');
    return m ? m[1] : '';
  }

  function safeUrl(u) {
    if (!u) return '';
    if (/^https?:\/\//i.test(u)) return u;
    return /^([a-z][a-z0-9+.-]*:|\/\/)/i.test(u) ? '' : u;
  }

  function normalize(items) {
    return items
      .filter((s) => typeof s === 'string')
      .map((s) => {
        const video = youtubeId(s);
        return { video, image: video ? '' : safeUrl(s) };
      })
      .filter((e) => e.video || e.image);
  }

  let dialog = null;

  function openVideo(id) {
    if (!dialog) {
      dialog = el('dialog', 'g-dialog');
      const close = el('button', 'g-close', '×');
      close.type = 'button';
      close.setAttribute('aria-label', 'Close');
      close.addEventListener('click', () => dialog.close());
      dialog.append(close, el('div', 'g-dialog-video'));
      dialog.addEventListener('click', (ev) => { if (ev.target === dialog) dialog.close(); });
      dialog.addEventListener('close', () => dialog.querySelector('.g-dialog-video').replaceChildren());
      document.body.append(dialog);
    }
    const f = el('iframe');
    f.src = 'https://www.youtube-nocookie.com/embed/' + id + '?autoplay=1';
    f.title = 'Video';
    f.allow = 'autoplay; encrypted-media; picture-in-picture';
    f.allowFullscreen = true;
    dialog.querySelector('.g-dialog-video').replaceChildren(f);
    dialog.showModal();
  }

  function buildTile(e) {
    const tile = el('figure', 'g-tile');
    const media = el('div', 'g-media');
    const img = el('img');
    img.alt = '';
    img.loading = 'lazy';
    if (e.video) {
      img.src = 'https://i.ytimg.com/vi/' + e.video + '/hqdefault.jpg';
      const btn = el('button');
      btn.type = 'button';
      btn.setAttribute('aria-label', 'Play video');
      btn.append(img, el('span', 'g-play'));
      btn.addEventListener('click', () => openVideo(e.video));
      media.append(btn);
    } else {
      img.src = e.image;
      const a = el('a');
      a.href = e.image;
      a.target = '_blank';
      a.rel = 'noopener';
      a.append(img);
      media.append(a);
    }
    tile.append(media);
    return tile;
  }

  function init(items) {
    let cols = 0;
    let start = 0;

    function render() {
      row.replaceChildren(...items.slice(start, start + cols).map(buildTile));
      const pages = Math.ceil(items.length / cols);
      label.textContent = (start / cols + 1) + ' / ' + pages;
      prev.disabled = start === 0;
      next.disabled = start + cols >= items.length;
      pager.hidden = pages < 2;
    }

    function layout() {
      const w = row.clientWidth;
      if (!w) return;
      const n = Math.max(1, Math.min(MAX_COLS, Math.floor((w + GAP) / (MIN_TILE + GAP))));
      if (n === cols) return;
      cols = n;
      start -= start % cols;
      row.style.setProperty('--cols', cols);
      render();
    }

    prev.addEventListener('click', () => { start = Math.max(0, start - cols); render(); });
    next.addEventListener('click', () => { start += cols; render(); });
    new ResizeObserver(layout).observe(row);
    box.addEventListener('toggle', layout);

    section.hidden = false;
    document.getElementById('nav-gallery').hidden = false;
  }

  fetch(SOURCE, { cache: 'no-cache' })
    .then((res) => {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.text();
    })
    .then((src) => {
      const items = normalize(parseYaml(src));
      if (items.length) init(items);
    })
    .catch((err) => console.warn('Could not load ' + SOURCE + ':', err));
})();
