// Run from the repo root: node tests/sidebar_check.js <built site>. Runs catalog.js and params-slider.js with a minimal DOM
// against data/evals.json, or against the case that the SIDEBAR_CASE environment variable holds as JSON: { entries, search }.
const fs = require('fs');
const vm = require('vm');
const site = process.argv[2];
const given = JSON.parse(process.env.SIDEBAR_CASE || '{}');

const walk = n => n.children.filter(c => typeof c === 'object').flatMap(c => [c, ...walk(c)]);
const make = tag => {
  const node = {
    tag, children: [], listeners: {}, attrs: {}, dataset: {}, className: '', value: '', hidden: false, scrollTop: 0, html: null,
    style: { setProperty() {} },
    set textContent(t) { this.children = [String(t)]; },
    get textContent() { return this.children.map(c => typeof c === 'object' ? c.textContent : c).join(''); },
    set innerHTML(h) { this.html = h; },
    classList: {
      toggle(name, force) {
        const set = new Set(node.className.split(' ').filter(Boolean));
        const on = force === undefined ? !set.has(name) : force;
        set[on ? 'add' : 'delete'](name);
        node.className = [...set].join(' ');
        return on;
      }
    },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'class') this.className = String(v); },
    append(...c) { this.children.push(...c); },
    replaceChildren(...c) { this.children = c; },
    addEventListener(type, fn) { this.listeners[type] = fn; },
    removeEventListener() {}, contains() { return false; }, closest() { return null; }, scrollIntoView() {},
    querySelector(q) { return walk(this).find(c => q.startsWith('.') && c.className.split(' ').includes(q.slice(1))) || null; },
  };
  return node;
};

(async () => {
  const ids = {};
  for (const id of ['params-slider', 'rows-slider', 'dynamic-filters', 'catalog-params', 'catalog-rows', 'catalog-filters', 'filters-toggle', 'count', 'results', 'q', 'sort']) ids[id] = make('div');
  const title = make('div');
  title.className = 'facet-title';
  ids['catalog-rows'].append(title);
  const data = JSON.parse(fs.readFileSync(site + '/data/evals.json', 'utf8'));
  if (given.entries) data.entries = given.entries;
  if (given.filters) data.spec.filters = given.filters;
  let url = given.search || '';
  const sandbox = {
    window: {}, URLSearchParams, Option: function (text, value) { const o = make('option'); o.textContent = text; o.value = value; return o; },
    location: { search: url, pathname: '/evals.html', hash: '' },
    history: { replaceState(a, b, next) { url = next; } },
    document: { createElement: make, getElementById: id => ids[id] || null, body: { dataset: { catalog: 'evals' } }, activeElement: null },
    addEventListener() {}, removeEventListener() {}, CSS: { escape: s => s },
    fetch: async () => given.status ? { ok: false, status: given.status } : { ok: true, json: async () => data },
  };
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(site + '/params-slider.js', 'utf8'), sandbox);
  sandbox.ParamsSlider = sandbox.window.ParamsSlider;
  vm.runInContext(fs.readFileSync(site + '/catalog.js', 'utf8'), sandbox);
  await new Promise(r => setTimeout(r, 20));

  const panels = () => Object.fromEntries(ids['dynamic-filters'].children.map(section => [
    section.children[0].children[0].textContent,
    walk(section).filter(n => n.className.startsWith('chip ')).map(n => n.children[2].textContent),
  ]));
  // The text in the icon place of each chip. A chip with a glyph has none.
  const icons = () => walk(ids['dynamic-filters']).filter(n => n.className.startsWith('chip ')).map(n => n.children[1].textContent);
  const state = () => ({ icons: icons(), count: ids.count.textContent, panels: panels(), results: ids.results.children.length, order: ids.results.children.map(c => c.attrs.id), url,
    buttonHidden: ids['filters-toggle'].hidden, sliders: { params: !ids['catalog-params'].hidden, rows: !ids['catalog-rows'].hidden },
    rows: ids['rows-slider'].textContent, markup: Object.values(ids).flatMap(walk).filter(n => n.html !== null).map(n => n.html) });
  const out = { first: state() };
  if (given.pick) {
    const [title, key, value] = given.pick;
    const section = ids['dynamic-filters'].children.find(s => s.children[0].children[0].textContent === title);
    section.listeners.change({ target: { type: 'radio', name: key, value } });
    out.picked = state();
  }
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
