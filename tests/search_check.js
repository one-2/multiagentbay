// Run from the repo root: node tests/search_check.js <built site>. Runs search.js with a minimal DOM against search.json.
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const site = process.argv[2];
const node = tag => ({
  tag, children: [], listeners: {}, textContent: '', value: '',
  setAttribute() {}, append(...c) { this.children.push(...c); }, replaceChildren(...c) { this.children = c; },
  before() {}, addEventListener(type, fn) { this.listeners[type] = fn; }, querySelectorAll() { return []; },
});

async function run(query, reply) {
  const input = node('input'), out = node('div');
  input.form = node('form');
  input.value = '';
  const sandbox = {
    window: {}, URLSearchParams, location: { search: '?q=' + encodeURIComponent(query), pathname: '/', hash: '' },
    history: { replaceState() {} }, setTimeout, clearTimeout,
    document: { createElement: node, getElementById: id => id === 'search-all' ? input : out },
    fetch: async url => reply || { ok: true, json: async () => JSON.parse(fs.readFileSync(site + '/' + url, 'utf8')) },
  };
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(site + '/fuzzy.js', 'utf8'), sandbox);
  sandbox.Fuzzy = sandbox.window.Fuzzy;
  vm.runInContext(fs.readFileSync(site + '/search.js', 'utf8'), sandbox);
  await new Promise(r => setTimeout(r, 20));
  const list = out.children.find(c => c.tag === 'ul');
  return {
    count: out.children[0] ? out.children[0].textContent : '',
    hits: list ? list.children.map(li => ({ href: li.children[0].href, name: li.children[0].children[0].textContent })) : [],
    out,
  };
}

(async () => {
  const hrefs = r => r.hits.map(h => h.href);
  assert.ok(hrefs(await run('testdata model')).includes('card-testdata-model.html'));
  assert.ok(hrefs(await run('testdata')).includes('entry-evals-testdata-evals.html'));
  assert.strictEqual((await run('')).count, '');
  assert.ok((await run('zzzzqqqq')).count.startsWith('No matches for'));
  assert.strictEqual((await run('placeholder')).hits.length, 0);
  for (const q of ['(', '[unclosed', '<|im_start|>', '</s>', '{{x}}', '.*']) await run(q);
  assert.ok((await run('x', { ok: false, status: 404 })).out.children[0].textContent.startsWith('The data did not load (HTTP 404)'));
  console.log('search ok');
})().catch(e => { console.error(e); process.exit(1); });
