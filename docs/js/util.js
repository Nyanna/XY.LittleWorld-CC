(function (global) {
  'use strict';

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

  global.LW = { el, youtubeId, safeUrl };
})(window);
