// Run from the repo root: node tests/grid_check.js <built site>. Runs grid.js with a minimal DOM.
// The GRID_CASE environment variable holds as JSON: { models, visible } (model columns, and how many fit).
const fs = require('fs');
const vm = require('vm');
const { models, visible } = JSON.parse(process.env.GRID_CASE);
const WIDTH = 100, FIRST = 150, BOX = FIRST + visible * WIDTH;

const make = () => ({
  children: [], attrs: {}, dataset: {}, listeners: {}, textContent: '', hidden: false,
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'data-step') this.dataset.step = String(v); },
  append(...c) { this.children.push(...c); },
  addEventListener(type, fn) { this.listeners[type] = fn; },
});
const box = Object.assign(make(), { scrollLeft: 0, clientLeft: 0, clientWidth: BOX, scrollWidth: Math.max(BOX, FIRST + models * WIDTH) });
const rect = (left, width) => () => ({ left, right: left + width, width });
const corner = Object.assign(make(), { getBoundingClientRect: rect(0, FIRST) });
const heads = Array.from({ length: models }, (_, i) => Object.assign(make(), {
  getBoundingClientRect: () => rect(FIRST + i * WIDTH - box.scrollLeft, WIDTH)(),
}));
box.getBoundingClientRect = rect(0, BOX);
box.querySelectorAll = () => [corner, ...heads];
const moves = [];
box.scrollBy = ({ left, top }) => {
  if (top !== undefined) return moves.push([left, top]);
  box.scrollLeft = Math.min(Math.max(box.scrollLeft + left, 0), box.scrollWidth - box.clientWidth);
  box.listeners.scroll();
};
vm.runInNewContext(fs.readFileSync(process.argv[2] + '/grid.js', 'utf8'), {
  document: { querySelector: () => models === null ? null : box, createElement: make }, addEventListener() {},
});

const pager = corner.children[0];
const state = () => pager && { hidden: pager.hidden, text: pager.children[0].textContent, previous: pager.children[1].attrs['aria-disabled'] === 'true', next: pager.children[2].attrs['aria-disabled'] === 'true' };
const out = { first: state() || null };
if (pager && !pager.hidden) {
  pager.children[2].listeners.click();
  out.next = state();
}
if (pager) {
  // A focused link under the fixed column or row moves out from under them. A clear one stays.
  const link = (left, top, keyboard = true) => ({ closest: () => true, matches: () => keyboard, getBoundingClientRect: () => ({ left, top }) });
  corner.getBoundingClientRect = () => ({ right: FIRST, bottom: 80 });
  box.listeners.focusin({ target: link(FIRST - 50, 30) });
  box.listeners.focusin({ target: link(FIRST + 50, 200) });
  box.listeners.focusin({ target: { closest: () => null } });
  box.listeners.focusin({ target: link(FIRST - 50, 30, false) });  // a mouse click: no scroll
  out.moves = moves;
}
console.log(JSON.stringify(out));
