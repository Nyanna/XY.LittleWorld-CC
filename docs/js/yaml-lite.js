(function (global) {
  'use strict';

  const indentOf = (line) => line.length - line.trimStart().length;

  // Minimal YAML subset: a list of flat maps or of plain scalars. Values are plain or quoted scalars,
  // block scalars (| and >) or lists of scalars. Only full-line comments, no tabs.
  function scalar(v) {
    const q = v.charAt(0);
    if (v.length > 1 && q === v.charAt(v.length - 1)) {
      if (q === '"') return v.slice(1, -1).replace(/\\(.)/g, (_, c) => (c === 'n' ? '\n' : c));
      if (q === '\'') return v.slice(1, -1).replace(/''/g, '\'');
    }
    return v;
  }

  function blockScalar(lines, style) {
    const filled = lines.filter((l) => l.trim());
    if (!filled.length) return '';
    const base = Math.min(...filled.map(indentOf));
    let text = lines.map((l) => l.slice(base)).join('\n').trim();
    if (style === '>') text = text.replace(/([^\n])\n(?!\n)/g, '$1 ');
    return text;
  }

  function parseYaml(src) {
    const lines = src.replace(/\r\n?/g, '\n').split('\n');
    const items = [];
    let item = null;
    let listKey = null;
    let listIndent = 0;
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (!line.trim() || line.trimStart().startsWith('#')) continue;

      const li = listKey && line.match(/^(\s+)-\s+(.*)$/);
      if (li && li[1].length >= listIndent) {
        if (!Array.isArray(item[listKey])) item[listKey] = [];
        item[listKey].push(scalar(li[2].trim()));
        continue;
      }

      const m = line.match(/^(-\s+|\s+)([A-Za-z_][\w-]*):(?:\s+(.*))?$/);
      const plain = !m && line.match(/^-\s+(.+)$/);
      if (plain) {
        items.push(scalar(plain[1].trim()));
        item = null;
        listKey = null;
        continue;
      }
      if (!m || (!item && m[1].charAt(0) !== '-')) throw new Error('Unsupported YAML at line ' + (i + 1));
      if (m[1].charAt(0) === '-') {
        item = Object.create(null);
        items.push(item);
      }
      listKey = null;
      const keyIndent = m[1].length;
      const value = (m[3] || '').trim();
      if (/^[|>][+-]?$/.test(value)) {
        const block = [];
        while (i + 1 < lines.length && (!lines[i + 1].trim() || indentOf(lines[i + 1]) > keyIndent)) {
          block.push(lines[++i]);
        }
        item[m[2]] = blockScalar(block, value.charAt(0));
      } else {
        item[m[2]] = scalar(value);
        if (value === '') {
          listKey = m[2];
          listIndent = keyIndent;
        }
      }
    }
    return items;
  }

  global.parseYaml = parseYaml;
})(window);
