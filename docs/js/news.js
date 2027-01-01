(function () {
  'use strict';
  const SOURCE = 'data/news.yml';
  const MAX_TILES = 6;
  const PLACEHOLDER = 'dokuwiki/media/wiki/favicon.ico';

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  };
  // parseYaml() is provided by yaml-lite.js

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
      .filter((e) => e.title)
      .map((e) => ({
        date: /^\d{4}-\d{2}-\d{2}$/.test(e.date || '') ? e.date : '',
        title: e.title,
        text: e.text || '',
        video: youtubeId(e.video),
        image: safeUrl(e.image)
      }))
      .sort((a, b) => b.date.localeCompare(a.date));
  }

  function mediaFor(e) {
    if (e.video) {
      const f = el('iframe');
      f.src = 'https://www.youtube-nocookie.com/embed/' + e.video;
      f.title = e.title;
      f.loading = 'lazy';
      f.allow = 'encrypted-media; picture-in-picture';
      f.allowFullscreen = true;
      return f;
    }
    if (e.image) {
      const img = el('img');
      img.src = e.image;
      img.alt = '';
      img.loading = 'lazy';
      return img;
    }
    return null;
  }

  function textFor(text) {
    const box = el('div', 'entry-text');
    text.split(/\n{2,}/).forEach((p) => box.append(el('p', null, p)));
    return box;
  }

  function timeEl(date) {
    const t = el('time', null, date);
    t.dateTime = date;
    return t;
  }

  function buildTile(e) {
    const tile = el('article', 'tile');
    const frame = el('div', 'tile-img');
    let media = mediaFor(e);
    if (!media) {
      media = el('img', 'placeholder');
      media.src = PLACEHOLDER;
      media.alt = '';
    }
    frame.append(media);
    const body = el('div', 'tile-body');
    if (e.date) body.append(timeEl(e.date));
    body.append(el('h3', null, e.title));
    if (e.text) {
      const text = textFor(e.text);
      text.classList.add('clamped');
      const more = el('button', 'more', 'Read more');
      more.type = 'button';
      more.hidden = true;
      more.setAttribute('aria-expanded', 'false');
      more.addEventListener('click', () => {
        const open = !text.classList.toggle('clamped');
        more.textContent = open ? 'Show less' : 'Read more';
        more.setAttribute('aria-expanded', String(open));
      });
      body.append(text, more);
      requestAnimationFrame(() => {
        more.hidden = text.scrollHeight <= text.clientHeight + 1;
      });
    }
    tile.append(frame, body);
    return tile;
  }

  function buildArchiveItem(e) {
    const li = el('li');
    if (e.date) li.append(timeEl(e.date));
    const toggle = el('button', 'more', e.title);
    toggle.type = 'button';
    toggle.setAttribute('aria-expanded', 'false');
    const body = el('div', 'entry-body');
    body.hidden = true;
    toggle.addEventListener('click', () => {
      if (!body.hasChildNodes()) {
        const media = mediaFor(e);
        if (media) body.append(media);
        if (e.text) body.append(textFor(e.text));
      }
      body.hidden = !body.hidden;
      toggle.setAttribute('aria-expanded', String(!body.hidden));
    });
    li.append(toggle, body);
    return li;
  }

  const tiles = document.querySelector('.tiles');

  function fitRow() {
    const cols = getComputedStyle(tiles).gridTemplateColumns.split(' ').length;
    Array.from(tiles.children).forEach((t, i) => { t.hidden = i >= cols; });
  }
  new ResizeObserver(fitRow).observe(tiles);

  function render(entries) {
    const grid = tiles;
    grid.querySelectorAll('.tag-new').forEach((n) => n.remove());
    grid.prepend(...entries.slice(0, MAX_TILES).map(buildTile));
    while (grid.children.length > MAX_TILES) grid.lastElementChild.remove();

    const body = grid.firstElementChild.querySelector('.tile-body');
    const tag = el('span', 'tag tag-new', 'Latest');
    const time = body.querySelector('time');
    if (time) time.after(tag); else body.prepend(tag);
    fitRow();

    const archive = document.querySelector('.archive');
    const list = el('ul');
    entries.forEach((e) => list.append(buildArchiveItem(e)));
    archive.querySelector('summary').after(el('h3', null, 'Updates'), list);
    const count = document.getElementById('archive-count');
    count.textContent = Number(count.textContent) + entries.length;
  }

  fetch(SOURCE, { cache: 'no-cache' })
    .then((res) => {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.text();
    })
    .then((src) => {
      const entries = normalize(parseYaml(src));
      if (entries.length) render(entries);
    })
    .catch((err) => console.warn('Could not load ' + SOURCE + ':', err));
})();
