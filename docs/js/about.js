(function () {
  'use strict';
  const SOURCE = 'data/about.yml';
  const grid = document.getElementById('features');

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  };

  function safeUrl(u) {
    if (!u) return '';
    if (/^https?:\/\//i.test(u)) return u;
    return /^([a-z][a-z0-9+.-]*:|\/\/)/i.test(u) ? '' : u;
  }

  function normalize(items) {
    return items
      .filter((e) => e.title)
      .map((e) => ({ title: e.title, image: safeUrl(e.image), items: [].concat(e.items || []) }));
  }

  function buildCard(f) {
    const card = el('article', f.image ? 'feature' : 'feature plain');
    if (f.image) {
      const img = el('img');
      img.src = f.image;
      img.alt = '';
      img.loading = 'lazy';
      card.append(img);
    }
    const body = el('div');
    body.append(el('h3', null, f.title));
    if (f.items.length) {
      const list = el('ul');
      f.items.forEach((t) => list.append(el('li', null, t)));
      body.append(list);
    }
    card.append(body);
    return card;
  }

  fetch(SOURCE, { cache: 'no-cache' })
    .then((res) => {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.text();
    })
    .then((src) => grid.replaceChildren(...normalize(parseYaml(src)).map(buildCard)))
    .catch((err) => {
      console.warn('Could not load ' + SOURCE + ':', err);
      grid.replaceChildren(el('p', null, 'The feature list could not be loaded.'));
    });
})();
