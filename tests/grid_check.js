// Run from the repo root: node tests/grid_check.js <built site>. Runs grid.js with a minimal DOM.
// The GRID_CASE environment variable holds as JSON: { models, visible, flipped, hidden } (columns, how many fit,
// transposed, and how many are hidden) for the pager, or { tools: true } for the tools.
const fs = require('fs');
const vm = require('vm');
const input = JSON.parse(process.env.GRID_CASE);
const script = () => fs.readFileSync(process.argv[2] + '/grid.js', 'utf8');
if (input.tools) tools(); else pager(input);

// The tools of the grid, with a DOM of 2 models, 2 evals and 2 categories. Eval Alpha has 1 size sub-row and is in category 0;
// eval Beta is in category 1. A category row has the count of the evals of its category that have a value.
function tools() {
  class Node {
    constructor(tag, textContent = '') {
      Object.assign(this, { tag, textContent, children: [], parentElement: null, classes: new Set(), attrs: {}, dataset: {}, listeners: {},
                            hidden: false, inert: false, style: {}, offsetWidth: 100 });
    }
    get classList() {
      return { add: c => this.classes.add(c), contains: c => this.classes.has(c), toggle: (c, on) => on ? this.classes.add(c) : this.classes.delete(c) };
    }
    get cells() { return this.children.filter(c => c.tag === 'td' || c.tag === 'th'); }
    get rows() { return this.children.filter(c => c.tag === 'tr'); }
    append(...nodes) {
      for (const node of nodes) {
        if (node.parentElement) node.parentElement.children.splice(node.parentElement.children.indexOf(node), 1);
        node.parentElement = this;
        this.children.push(node);
      }
    }
    replaceChildren(...nodes) { for (const child of [...this.children]) child.parentElement = null; this.children = []; this.append(...nodes); }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    removeAttribute(k) { delete this.attrs[k]; }
    addEventListener(type, fn) { this.listeners[type] = fn; }
    dispatchEvent(event) { this.listeners[event.type]?.(event); }
  }
  const tree = (tag, ...children) => { const node = new Node(tag); node.append(...children); return node; };
  const cell = (tag, text) => new Node(tag, text);
  // texts[0] is the label; the other texts are the values of the 2 models.
  const row = (cat, name, kind, ...texts) => {
    const node = tree('tr', ...texts.map((text, i) => cell(i ? 'td' : 'th', text)));
    Object.assign(node.dataset, { cat, name });
    if (kind) node.classList.add(kind);
    return node;
  };
  const corner = cell('th', ''), name = new Node('span', 'Eval');
  corner.querySelector = () => name;
  const m1 = cell('th', 'm1'), m2 = cell('th', 'm2');
  m1.dataset.dev = 'X'; m2.dataset.dev = 'Y';
  const thead = tree('thead', tree('tr', corner, m1, m2));
  const body = tree('tbody', row('0', 'Alpha eval', '', 'A', 'A1', 'A2'), row('0', 'Alpha eval', 'size', 'a', 'a1', 'a2'),
                    row('1', 'Beta test', '', 'B', 'B1', 'B2'),
                    row('0', 'Collusion', 'catrow', 'C0', '1 of 1', '0 of 1'), row('1', 'Oversight', 'catrow', 'C1', '1 of 1', '1 of 1'));
  const tfoot = tree('tfoot', tree('tr', cell('th', 'cover'), cell('td', 'c1'), cell('td', 'c2')));
  const table = Object.assign(tree('table', thead, body, tfoot), { tHead: thead, tBodies: [body], tFoot: tfoot });
  const box = tree('div', table);
  const field = (tag, value = '') => Object.assign(new Node(tag), { value });
  const search = field('input'), select = field('select'), dev = field('select'), picker = field('select', '0');
  const flip = new Node('button'), full = new Node('button', 'Full screen'), cats = new Node('button');
  Object.assign(cats.dataset, { tip: 'Categories tip', tipOn: 'Evals tip' });
  Object.assign(full.dataset, { tip: 'Full tip', tipOn: 'Back tip' });
  const found = new Node('span'), bar = Object.assign(new Node('div'), { hidden: true });
  const controls = { search, category: select, dev, pick: picker, cats, flip, full };
  bar.querySelector = sel => sel === '.found' ? found : controls[sel.match(/data-act=(\w+)/)[1]];
  const frame = tree('div', box), behind = new Node('p'), page = tree('body', behind, frame);
  frame.querySelector = sel => ({ '.scroll': box, table, '.tools': bar })[sel];
  let popup = null;
  const document = {
    body: page, documentElement: new Node('html'), listeners: {},
    querySelector: sel => sel === '.frame' ? frame : sel === ':popover-open' ? popup : null,
    createElement: tag => new Node(tag),
    addEventListener(type, fn) { this.listeners[type] = fn; },
  };
  vm.runInNewContext(script(), { document, addEventListener() {}, innerWidth: 1000, Event: class { constructor(type) { this.type = type; } } });

  const texts = nodes => nodes.filter(n => !n.hidden).map(n => n === corner ? name.textContent : n.textContent.replace(' (selected)', ''));
  const grid = () => ({
    head: texts(thead.rows[0].cells), body: body.rows.filter(r => !r.hidden).map(r => texts(r.cells)),
    foot: tfoot.hidden ? null : texts(tfoot.rows[0].cells),
  });
  // The values of the evals, in the page and shown: the cells of the rows (transposed: the columns) of evals, not of categories.
  const evalCells = () => {
    const all = [...body.rows, ...thead.rows].flatMap(r => r.cells).filter(c => /^[Aa]\d$|^B\d$/.test(c.textContent));
    return [all.length, all.filter(c => !c.hidden && !c.parentElement.hidden).length];
  };
  const marks = () => ({ heads: [m1, m2].map(m => m.classes.has('picked')), cells: body.rows.length && [...body.rows, ...thead.rows].flatMap(r => r.cells)
                         .filter(c => c.classes.has('picked')).map(c => c.textContent) });
  const screen = () => [frame.classList.contains('full'), full.textContent, behind.inert];
  const click = node => node.listeners.click();
  const choose = (node, value) => { node.value = value; node.listeners[node === search ? 'input' : 'change'](); };
  const group = corner.children.find(c => c.className === 'group');
  const state = () => ({ ...grid(), values: evalCells(), found: found.textContent, cats: cats.attrs['aria-pressed'], tip: cats.dataset.tip,
                         group: [group.attrs['aria-expanded'], group.children[1].textContent, group.dataset.tip], marks: marks() });
  const out = { start: state() };
  const sizes = body.rows[0].cells[0].children[0];
  out.button = [sizes.textContent, sizes.attrs['aria-expanded']];
  click(sizes); out.button.push(sizes.attrs['aria-expanded']); out.sizes = grid();
  click(flip); out.flip = grid(); out.scopes = [thead.rows[0].cells[0] && body.rows[0].cells[0].scope, thead.rows[0].cells[1].scope];
  choose(select, '1'); out.category = grid();
  click(flip); out.back = grid();
  choose(select, ''); out.all = grid();
  choose(dev, 'Y'); out.dev = grid(); choose(dev, '');
  click(full); out.full = screen();
  popup = {}; document.listeners.keydown({ key: 'Escape' }); out.escape_with_popup = screen();
  popup = null; document.listeners.keydown({ key: 'Escape' }); out.escape = screen();

  // Search, Categories, the group toggle and the model picker: each state, then the states together.
  choose(search, 'alp'); out.search = state();
  choose(search, 'alp be'); out.search_none = state();
  choose(search, 'ALPH'); out.search_case = state();
  choose(search, 'lph'); out.search_short = state();  // 3 characters: must start a word
  choose(search, '');
  click(cats); out.cats = state();
  choose(search, 'coll'); out.cats_search = state();
  choose(search, ''); choose(select, '1'); out.cats_category = state();
  choose(select, ''); click(cats); out.cats_off = state();
  click(group); out.collapsed = state();
  choose(picker, '1'); out.pick_second = state();
  click(group); out.expanded_pick = state();
  // Everything at once: Transpose, search, Categories, collapsed models, Full screen. Then each one off, in turn.
  click(flip); choose(search, 'alpha'); click(cats); click(group); click(full);
  out.combined = { ...state(), screen: screen() };
  choose(search, ''); out.combined_search_off = state();
  click(cats); out.combined_cats_off = state();
  click(flip); out.combined_flip_off = state();
  click(group); out.combined_group_off = state();
  document.listeners.keydown({ key: 'Escape', target: search }); out.combined_screen_off = screen();

  // The tips: a tip shows on focus and goes on Escape; its text is that of the control; one tip for a control.
  cats.getBoundingClientRect = () => ({ bottom: 40, left: 990 });
  const target = { closest: () => cats };
  const tip = frame.children.find(c => c.attrs.role === 'tooltip');
  frame.listeners.focusin({ target });
  out.tip = [tip.hidden, tip.textContent, tip.style.top, tip.style.left, cats.attrs['aria-describedby']];
  document.listeners.keydown({ key: 'Escape', target: cats });
  out.tip_gone = [tip.hidden, cats.attrs['aria-describedby'] ?? null];
  frame.listeners.mouseover({ target: { closest: () => null } });
  out.tip_none = tip.hidden;
  console.log(JSON.stringify(out));
}

// The pager and the focus handler.
function pager({ models, visible, flipped = false, hidden = 0 }) {
const WIDTH = 100, FIRST = 150, BOX = FIRST + visible * WIDTH;

const make = () => ({
  children: [], attrs: {}, dataset: {}, listeners: {}, textContent: '', hidden: false,
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'data-step') this.dataset.step = String(v); },
  append(...c) { this.children.push(...c); },
  addEventListener(type, fn) { this.listeners[type] = fn; },
});
const box = Object.assign(make(), { scrollLeft: 0, clientLeft: 0, clientTop: 0, clientWidth: BOX, clientHeight: 500,
  scrollWidth: Math.max(BOX, FIRST + (models - hidden) * WIDTH), classList: { contains: c => c === 'flipped' && flipped } });
const rect = (left, width) => () => ({ left, right: left + width, width });
const corner = Object.assign(make(), { getBoundingClientRect: rect(0, FIRST) });
const heads = Array.from({ length: models }, (_, i) => Object.assign(make(), {
  hidden: i >= models - hidden, getBoundingClientRect: () => rect(FIRST + i * WIDTH - box.scrollLeft, WIDTH)(),
}));
box.getBoundingClientRect = rect(0, BOX);
box.querySelectorAll = () => [corner, ...heads];
const moves = [];
box.scrollBy = ({ left, top }) => {
  if (top !== undefined) return moves.push([left, top]);
  box.scrollLeft = Math.min(Math.max(box.scrollLeft + left, 0), box.scrollWidth - box.clientWidth);
  box.listeners.scroll();
};
vm.runInNewContext(script(), {
  document: { querySelector: sel => sel === '.scroll' && models !== null ? box : null, createElement: make }, addEventListener() {},
});

const pager = corner.children[0];
const state = () => pager && { hidden: pager.hidden, text: pager.children[0].textContent, previous: pager.children[1].attrs['aria-disabled'] === 'true', next: pager.children[2].attrs['aria-disabled'] === 'true' };
const out = { first: state() || null };
if (pager && !pager.hidden) {
  pager.children[2].listeners.click();
  out.next = state();
}
if (pager) {
  // A focused control under the fixed column or row, or past an edge of the box, moves clear. A clear one stays.
  const link = (left, top, { keyboard = true, column = 1, head = false } = {}) => ({
    closest: sel => sel === 'thead' ? head || null : sel === '[popover]' ? null : { cellIndex: column, closest: s => head && s === 'thead' ? {} : null },
    matches: () => keyboard, getBoundingClientRect: () => ({ left, top, right: left + 80, bottom: top + 20 }),
  });
  corner.getBoundingClientRect = () => ({ right: FIRST, bottom: 80 });
  box.getBoundingClientRect = () => ({ left: 0, top: 0, right: BOX, width: BOX });
  const focus = target => box.listeners.focusin({ target });
  focus(link(FIRST - 50, 30));
  focus(link(FIRST + 50, 200));
  focus(link(BOX - 10, 500));
  focus(link(20, 30, { column: 0 }));
  focus(link(FIRST - 50, 30, { head: true }));
  focus({ closest: () => null });  // not in a cell
  focus(link(FIRST - 50, 30, { keyboard: false }));  // a mouse click: no scroll
  out.moves = moves;
}
console.log(JSON.stringify(out));
}
