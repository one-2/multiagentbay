// Browser check of the grid controls. Usage: node tests/grid_browser_check.js <built site dir> [screenshot dir]
// Needs Playwright (NODE_PATH set to a folder that holds it). It is not part of CI. tests/test_card_pages.py runs it
// when GRID_BROWSER=1.
//
// For each viewport (390 and 1280 px) and each colour scheme (light and dark) it sets every control state, and every
// combination in turn, and checks four things:
//   1. The page still holds every value: the count and the text of the value buttons do not change.
//   2. The number of visible values equals a count worked out here from the page, not from grid.js.
//   3. aria-pressed and aria-expanded say what the control does; the page is not wider than the window.
//   4. No console error.
const path = require('path');
const { chromium } = require('playwright');

const site = path.resolve(process.argv[2] || '_site');
const shots = process.argv[3] && path.resolve(process.argv[3]);
const url = 'file://' + path.join(site, 'grid.html');
const failures = [];
let checks = 0;
const check = (ok, what) => { checks++; if (!ok) failures.push(what); };
const same = (a, b, what) => check(JSON.stringify(a) === JSON.stringify(b), `${what}: got ${JSON.stringify(a)}, want ${JSON.stringify(b)}`);

// One retry: Chromium can refuse a screenshot while it paints several pages at once.
const shoot = async (page, file) => { try { await page.screenshot({ path: file }); } catch (e) { await page.waitForTimeout(200); await page.screenshot({ path: file }); } };

const plain = text => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();

// What the page holds, read from the loaded page.
const VALUE = 'button.val:not(:has(.tally))', TALLY = 'button.val:has(.tally)';
const inventory = page => page.evaluate(([VALUE, TALLY]) => {
  const evalRows = [...document.querySelectorAll('tbody tr[data-cat]:not(.catrow)')];
  // has[i] is 1 when the row holds a value button for model i.
  const hasOf = row => [...row.cells].slice(1).map(cell => cell.querySelector(VALUE) ? 1 : 0);
  const rows = [];
  for (const row of evalRows) {
    if (row.classList.contains('size')) rows[rows.length - 1].subs.push(hasOf(row));
    else rows.push({ cat: row.dataset.cat, name: row.dataset.name, has: hasOf(row), subs: [] });
  }
  const catRows = [...document.querySelectorAll('tbody tr.catrow')].map(row => ({ cat: row.dataset.cat, name: row.dataset.name, has: [...row.cells].slice(1).map(() => 1) }));
  return {
    models: document.querySelectorAll('.tools [data-act=pick] option').length,
    rows, catRows,
    evalValues: document.querySelectorAll(VALUE).length,
    catValues: document.querySelectorAll(TALLY).length,
    text: [...document.querySelectorAll(VALUE)].map(b => b.textContent).sort().join('|'),
  };
}, [VALUE, TALLY]);

// The visible value buttons of each kind.
const visible = page => page.evaluate(([VALUE, TALLY]) => {
  const count = selector => [...document.querySelectorAll(selector)].filter(b => b.checkVisibility()).length;
  return { evals: count(VALUE), cats: count(TALLY), wide: document.documentElement.scrollWidth > innerWidth };
}, [VALUE, TALLY]);

const expect = (inv, s) => {
  const words = plain(s.query).split(' ').filter(Boolean);
  const named = name => words.every(w => w.length >= 4 ? plain(name).includes(w) : (' ' + plain(name)).includes(' ' + w));
  const inCat = row => !s.category || row.cat === s.category;
  const columns = s.expanded ? [...inv.rows[0].has.keys()] : [s.pick];
  const sum = has => columns.reduce((n, i) => n + has[i], 0);
  if (s.cats) return { evals: 0, cats: inv.catRows.filter(r => inCat(r) && named(r.name)).reduce((n, r) => n + sum(r.has), 0) };
  let n = 0;
  for (const row of inv.rows.filter(r => inCat(r) && named(r.name))) {
    n += sum(row.has);
    // The test opens the Sizes button of the first eval that has sizes: it is the first row in the page.
    if (s.sizes && row === inv.rows.find(r => r.subs.length)) for (const sub of row.subs) n += sum(sub);
  }
  return { evals: n, cats: 0 };
};

async function run(browser, width, scheme) {
  const label = `${width}px ${scheme}`;
  const context = await browser.newContext({ viewport: { width, height: 800 }, colorScheme: scheme });
  const page = await context.newPage();
  const errors = [];
  page.on('console', m => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto(url);
  const inv = await inventory(page);
  const s = { query: '', category: '', cats: false, expanded: true, flipped: false, full: false, pick: 0, sizes: false };

  const settle = () => page.waitForTimeout(30);
  const state = async name => {
    await settle();
    const now = await inventory(page);
    same([now.evalValues, now.text === inv.text, now.catValues], [inv.evalValues, true, inv.catValues], `${label} ${name}: values kept`);
    const got = await visible(page);
    const want = expect(inv, s);
    same([got.evals, got.cats], [want.evals, want.cats], `${label} ${name}: visible values (evals, category tallies)`);
    check(!got.wide, `${label} ${name}: page is wider than the window`);
    const marks = await page.evaluate(() => ({
      cats: document.querySelector('[data-act=cats]').getAttribute('aria-pressed'),
      flip: document.querySelector('[data-act=flip]').getAttribute('aria-pressed'),
      group: document.querySelector('button.group').getAttribute('aria-expanded'),
      full: document.querySelector('.frame').classList.contains('full'),
      flipped: document.querySelector('.scroll').classList.contains('flipped'),
    }));
    same(marks, { cats: String(s.cats), flip: String(s.flipped), group: String(s.expanded), full: s.full, flipped: s.flipped }, `${label} ${name}: marks`);
    if (shots) await shoot(page, path.join(shots, `${width}-${scheme}-${name}.png`));
  };
  const frame = () => page.locator('.frame');
  const act = name => page.locator(`[data-act=${name}]`);
  // Scroll so that the tools sit below the fixed site header, as a reader leaves them.
  // The pointer moves off the header too, so that its Catalogs menu (it opens on hover) does not cover a control.
  const align = async () => { await page.mouse.move(2, 600); await page.evaluate(() => scrollBy(0, document.querySelector('.tools').getBoundingClientRect().top - 90)); };
  const choose = async (name, value) => { await align(); await act(name).selectOption(value); };
  const toggle = async (name, key) => { await align(); await act(name).click(); s[key] = !s[key]; };
  const query = async text => { await align(); await act('search').fill(text); s.query = text; };
  const group = async () => { await align(); await page.locator('button.group').click(); s.expanded = !s.expanded; };
  const screen = async () => { await align(); await act('full').click(); s.full = !s.full; };
  const sizes = async () => { await align(); await page.locator('button.sizes').first().click(); s.sizes = !s.sizes; };

  await align();
  check(await page.locator('.tools').isVisible(), `${label}: tools show when script runs`);
  await state('start');

  // Names for the search: a word of the third eval row, and one that matches nothing.
  const word = plain(inv.rows[2].name).split(' ').find(w => w.length >= 4);
  const want = inv.rows.filter(r => plain(r.name).includes(word)).length;
  check(want >= 1, `${label}: search word ${word} matches an eval`);

  // One control at a time, then back.
  await query(word); await state('search');
  const found = await page.locator('.found').textContent();
  check(found === `${want} of ${inv.rows.length} evals`, `${label}: status text ${found}`);
  await query('zzzzqq'); await state('search-none');
  check((await page.locator('.found').textContent()) === `0 of ${inv.rows.length} evals`, `${label}: status text for no match`);
  await query(word.toUpperCase()); await state('search-upper');
  await query(''); await state('search-clear');
  await toggle('cats', 'cats'); await state('categories');
  await query(plain(inv.catRows[1].name).split(' ')[0].slice(0, 5)); await state('categories-search');
  await query(''); await toggle('cats', 'cats'); await state('categories-off');
  await group(); await state('collapsed');
  await choose('pick', '3'); s.pick = 3; await state('pick-4th');
  check(await page.locator('thead th:not([hidden]) a, tbody th[scope=row]:not([hidden]) a').first().textContent() !== '', `${label}: picked model shows`);
  await group(); await state('expanded-with-pick');
  const picked = await page.locator('.picked').count();
  check(picked > 0, `${label}: the pick is highlighted while expanded`);
  await group(); await state('collapsed-again');
  check((await page.locator('.picked').count()) === 0, `${label}: no highlight while collapsed`);
  await group(); await state('expanded-again');
  await choose('category', '1'); s.category = '1'; await state('category');
  await choose('category', ''); s.category = ''; await state('category-all');
  await sizes(); await state('sizes-open');
  await sizes(); await state('sizes-closed');
  await toggle('flip', 'flipped'); await state('transpose');
  await toggle('flip', 'flipped'); await state('transpose-back');

  // The five states together, then each one off in turn.
  await toggle('flip', 'flipped');
  await query(word);
  await toggle('cats', 'cats');
  await group();
  await screen();
  await state('all-together');
  const fit = await frame().evaluate(el => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.right <= innerWidth, r.bottom <= innerHeight]; });
  same(fit, [0, 0, true, true], `${label} full screen fits the window`);
  check(await page.evaluate(() => { const out = [...document.querySelectorAll('a, button')].filter(e => !e.closest('.frame')); return out.length > 0 && out.every(e => e.closest('[inert]')); }), `${label}: page behind is inert`);
  await toggle('cats', 'cats'); await state('together-categories-off');
  await group(); await state('together-group-off');
  await query(''); await state('together-search-off');
  await toggle('flip', 'flipped'); await state('together-transpose-off');
  await screen(); await state('together-all-off');
  // Search, group and Transpose keep their state through Full screen both ways.
  await toggle('flip', 'flipped'); await group(); await query(word);
  await screen(); await state('full-with-state');
  await screen(); await state('full-with-state-closed');
  await toggle('flip', 'flipped'); await group(); await query(''); await state('reset');

  // Keyboard: the tab order, Enter and Space, Escape.
  await act('search').focus();
  const order = [];
  for (let i = 0; i < 6; i++) {
    order.push(await page.evaluate(() => document.activeElement.dataset.act || document.activeElement.tagName));
    await page.keyboard.press('Tab');
  }
  same(order, ['search', 'category', 'pick', 'cats', 'flip', 'full'], `${label} tab order`);
  await act('cats').focus(); await page.keyboard.press('Enter'); s.cats = true; await state('key-cats-enter');
  await page.keyboard.press('Space'); s.cats = false; await state('key-cats-space');
  await page.locator('button.group').focus(); await page.keyboard.press('Enter'); s.expanded = false; await state('key-group-enter');
  await page.keyboard.press('Space'); s.expanded = true; await state('key-group-space');
  await act('full').focus(); await page.keyboard.press('Enter'); s.full = true; await state('key-full');
  await page.keyboard.press('Escape'); s.full = false; await state('key-escape-leaves-full');
  // Escape in a search box with text clears the box and stays in full screen.
  await screen(); await act('search').fill(word); s.query = word; await act('search').focus(); await page.keyboard.press('Escape');
  await settle();
  check(await frame().evaluate(el => el.classList.contains('full')), `${label}: Escape in the search box keeps full screen`);
  s.query = await act('search').inputValue();
  await state('key-escape-in-search');
  await page.keyboard.press('Escape'); await page.locator('body').press('Escape');
  await settle();
  s.full = await frame().evaluate(el => el.classList.contains('full'));
  check(!s.full, `${label}: a second Escape leaves full screen`);
  await state('key-escape-twice');
  // Escape with a popover open closes the popover only.
  await screen();
  await page.locator('tbody tr:not([hidden]) td:not([hidden]) button.val').first().click();
  check(await page.locator(':popover-open').count() === 1, `${label}: popover opens in full screen`);
  await page.keyboard.press('Escape');
  check(await page.locator(':popover-open').count() === 0 && s.full, `${label}: Escape closes the popover only`);
  await screen(); await state('after-popover');

  // The tip of each control: shows on focus, stays inside the window, goes on Escape.
  for (const name of ['search', 'category', 'pick', 'cats', 'flip', 'full']) {
    await act(name).focus();
    await page.keyboard.press('Shift+Tab'); await page.keyboard.press('Tab');
    const t = await page.evaluate(() => { const e = document.querySelector('.tip'); const r = e.getBoundingClientRect(); return { shown: !e.hidden, left: r.left, right: r.right, bottom: r.bottom, text: e.textContent, by: document.activeElement.getAttribute('aria-describedby') }; });
    check(t.shown && t.text.length > 0 && t.left >= 0 && t.right <= width && t.by === 'grid-tip', `${label}: tip of ${name} ${JSON.stringify(t)}`);
    await page.keyboard.press('Escape');
    check(await page.evaluate(() => document.querySelector('.tip').hidden), `${label}: Escape hides the tip of ${name}`);
  }
  const groupTip = await (async () => { await page.locator('button.group').hover(); return page.evaluate(() => [document.querySelector('.tip').hidden, document.querySelector('.tip').textContent]); })();
  same(groupTip, [false, 'Collapse to show the selected model only'], `${label} group tip, expanded`);
  await page.locator('button.group').click();
  await page.locator('button.group').hover();
  same(await page.evaluate(() => document.querySelector('.tip').textContent), 'Expand to show all models', `${label} group tip, collapsed`);
  await page.locator('button.group').click();

  same(errors, [], `${label} console errors`);
  await context.close();
}

// Without script: every value shows, the tools and the category rows stay hidden, no group toggle.
async function plainPage(browser) {
  const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();
  await page.goto(url);
  const inv = await inventory(page);
  const got = await visible(page);
  same([got.evals, got.cats], [inv.evalValues, 0], 'no script: visible values (all, with the size rows)');
  check(inv.models > 0 && inv.evalValues >= got.evals, 'no script: models found');
  check(!(await page.locator('.tools').isVisible()), 'no script: tools hidden');
  same(await page.locator('button.group').count(), 0, 'no script: no group toggle');
  same(await page.locator('tr.catrow').evaluateAll(rows => rows.every(r => !r.checkVisibility())), true, 'no script: category rows hidden');
  if (shots) await shoot(page, path.join(shots, 'no-script.png'));
  const withScript = await browser.newContext();
  const other = await withScript.newPage();
  await other.goto(url);
  same((await inventory(other)).text === inv.text, true, 'no script: the same value buttons as with script');
  await context.close(); await withScript.close();
}

(async () => {
  const browser = await chromium.launch();
  const started = Date.now();
  await Promise.all([
    ...[390, 1280].flatMap(width => ['light', 'dark'].map(scheme => run(browser, width, scheme))),
    plainPage(browser),
  ]);
  await browser.close();
  console.log(JSON.stringify({ checks, failures, seconds: (Date.now() - started) / 1000 }, null, 1));
  process.exit(failures.length ? 1 : 0);
})();
