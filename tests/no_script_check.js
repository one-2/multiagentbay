// Browser check of the pages with JavaScript off. Usage: node tests/no_script_check.js <built site dir> [screenshot dir]
// Needs Playwright (NODE_PATH set to a folder that holds it). Not part of CI: tests/test_no_script.py runs it when NO_SCRIPT_BROWSER=1.
// For each page at 390 and 1280 px it checks: text in <main>, no visible control that needs script, no horizontal scroll,
// and, for a catalogue page, one list item for each entry of the data file.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const site = path.resolve(process.argv[2] || '_site');
const shots = process.argv[3] && path.resolve(process.argv[3]);
const catalogs = JSON.parse(fs.readFileSync(path.join(site, 'catalogs.json'))).entries;
const entry = Object.values(catalogs).flat()[0];
const pages = ['index', 'grid', 'catalogs', ...Object.keys(catalogs), `entry-${entry.catalog}-${entry.id}`, 'news', 'about'];
const failures = [];

(async () => {
  const browser = await chromium.launch();
  for (const width of [390, 1280]) {
    const page = await (await browser.newContext({ javaScriptEnabled: false, viewport: { width, height: 900 } })).newPage();
    for (const name of pages) {
      await page.goto('file://' + path.join(site, name + '.html'));
      const got = await page.evaluate(() => ({
        text: document.querySelector('main').innerText.trim().length,
        items: document.querySelectorAll('#results > li').length,
        visibleNeedsScript: [...document.querySelectorAll('.needs-js, #theme-toggle, #density-toggle, #q, #search-all')].filter(e => e.offsetParent).length,
        wide: document.documentElement.scrollWidth > innerWidth
      }));
      const want = catalogs[name] ? catalogs[name].length : null;
      if (got.text < (want === 0 ? 20 : 100)) failures.push(`${width} ${name}: main has ${got.text} characters`);
      if (got.visibleNeedsScript) failures.push(`${width} ${name}: ${got.visibleNeedsScript} control(s) that need script are visible`);
      if (got.wide) failures.push(`${width} ${name}: page is wider than the window`);
      if (want !== null && got.items !== want) failures.push(`${width} ${name}: ${got.items} list items, want ${want}`);
      if (shots) await page.screenshot({ path: path.join(shots, `${width}-${name}.png`), fullPage: true });
    }
  }
  await browser.close();
  console.log(JSON.stringify({ failures }));
  process.exit(failures.length ? 1 : 0);
})();
