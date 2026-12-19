// Home page search. Adapted from GlassBay search.js. Needs fuzzy.js. Only index.html loads this file.
// The first query loads search.json: model cards and the entries of all catalogues. The `q` URL parameter holds the query.
// Result text is data: it only goes into text nodes.
(() => {
  const LIMIT = 30;
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const input = document.getElementById('search-all');
  const out = document.getElementById('search-results');
  // One hidden live region announces the count. The result list itself is not live.
  const status = el('p', null, 'visually-hidden');
  status.setAttribute('aria-live', 'polite');
  out.before(status);

  let data = null;
  async function load() {
    if (!data) {
      const reply = await fetch('search.json');
      if (!reply.ok) throw new Error('HTTP ' + reply.status);
      data = await reply.json();
    }
    return data;
  }

  async function render() {
    const query = input.value.trim();
    const params = new URLSearchParams(location.search);
    if (query) params.set('q', query); else params.delete('q');
    history.replaceState(null, '', (params.size ? '?' + params : location.pathname) + location.hash);
    out.replaceChildren();
    status.textContent = '';
    if (!query) return;
    let items;
    try { ({ items } = await load()); } catch (err) {
      const note = el('p', 'The data did not load (' + err.message + '). Try again, or read ');
      const link = el('a', 'catalogs.json');
      link.href = 'catalogs.json';
      note.append(link, '.');
      out.replaceChildren(note);
      return;
    }
    if (query !== input.value.trim()) return; // a newer query renders itself
    out.replaceChildren();
    const needle = Fuzzy.query(query);
    const hits = items.map(item => [Fuzzy.score(item.words, needle), item]).filter(hit => hit[0]).sort((a, b) => b[0] - a[0]);
    const countText = hits.length === 1 ? '1 result' : hits.length + ' results';
    status.textContent = hits.length ? countText : 'No matches';
    if (!hits.length) { out.append(el('p', 'No matches for "' + query + '". Try fewer or different words.', 'search-count')); return; }
    out.append(el('p', countText, 'search-count'));
    const list = el('ul', null, 'search-list');
    for (const [, hit] of hits.slice(0, LIMIT)) {
      const item = el('li');
      const link = el('a');
      link.href = hit.href;
      link.append(el('b', hit.name), el('span', hit.group, 'search-cat'), el('span', hit.text, 'search-text'));
      item.append(link);
      list.append(item);
    }
    out.append(list);
    if (hits.length > LIMIT) out.append(el('p', 'Showing the first ' + LIMIT + '. Add words to narrow the search.', 'search-count'));
  }

  // Debounce typing. Arrow keys move between the search box and the result links.
  let timer = null;
  input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(render, 150); });
  const links = () => [...out.querySelectorAll('.search-list a')];
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' && links().length) { e.preventDefault(); links()[0].focus(); }
  });
  out.addEventListener('keydown', e => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const all = links(), i = all.indexOf(document.activeElement);
    if (i < 0) return;
    e.preventDefault();
    if (e.key === 'ArrowDown') all[Math.min(i + 1, all.length - 1)].focus();
    else if (i === 0) input.focus(); else all[i - 1].focus();
  });
  input.form.addEventListener('submit', e => e.preventDefault());
  input.value = new URLSearchParams(location.search).get('q') || '';
  if (input.value) render();
})();
