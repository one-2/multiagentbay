// The model grid: says which columns are on screen, and scrolls to the other columns.
(() => {
  const box = document.querySelector('.scroll');
  const all = box ? [...box.querySelectorAll('thead th')] : [];
  const corner = all[0];
  if (all.length < 2) return;
  // The columns change: the tools swap models and evals, and hide columns.
  const columns = () => [...box.querySelectorAll('thead th')].slice(1).filter(head => !head.hidden);
  // The columns are models, or (transposed) evals, or (transposed, with Categories) categories: [singular, plural].
  const nouns = () => box.classList.contains('flipped') ? (box.classList.contains('cats') ? ['category', 'categories'] : ['eval', 'evals']) : ['model', 'models'];

  const make = (tag, attrs, text) => {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text) node.textContent = text;
    return node;
  };
  const pager = make('span', { class: 'pager' });
  const status = make('span', { role: 'status' });
  const buttons = [[-1, '‹'], [1, '›']].map(([step, sign]) => make('button', { type: 'button', 'data-step': step }, sign));
  pager.append(status, ...buttons);
  corner.append(pager);

  // The first and last column (from 1) with at least half of it right of the fixed column.
  function shown(heads) {
    const left = corner.getBoundingClientRect().right, right = box.getBoundingClientRect().left + box.clientLeft + box.clientWidth;
    const seen = heads.map((head, i) => {
      const r = head.getBoundingClientRect();
      return Math.min(r.right, right) - Math.max(r.left, left) >= r.width / 2 ? i + 1 : 0;
    }).filter(Boolean);
    return seen.length ? [seen[0], seen[seen.length - 1]] : [1, 1];
  }

  function update() {
    const heads = columns(), [one, many] = nouns();
    buttons[0].setAttribute('aria-label', `Previous ${many}`);
    buttons[1].setAttribute('aria-label', `Next ${many}`);
    const end = box.scrollWidth - box.clientWidth;
    pager.hidden = end <= 1;
    if (pager.hidden) return;
    const [first, last] = shown(heads);
    const word = first === last ? one : many;
    const text = `${word[0].toUpperCase()}${word.slice(1)} ${first === last ? first : `${first}–${last}`} of ${heads.length}`;
    if (status.textContent !== text) status.textContent = text;
    // Not the disabled attribute: it drops keyboard focus to the body. A click at an end does not scroll.
    buttons[0].setAttribute('aria-disabled', box.scrollLeft <= 1);
    buttons[1].setAttribute('aria-disabled', box.scrollLeft >= end - 1);
  }

  for (const button of buttons) {
    button.addEventListener('click', () => {
      const heads = columns();
      const [first, last] = shown(heads);
      box.scrollBy({ left: Number(button.dataset.step) * (last - first + 1) * heads[0].getBoundingClientRect().width });
    });
  }
  // The browser does not know that the fixed row and column cover part of the box. Keep a focused control clear of them.
  box.addEventListener('focusin', event => {
    // Keyboard focus only: a scroll on mouse down moves the control from the pointer, and the click is lost.
    const cell = event.target.closest('td, th');
    if (!cell || event.target.closest('[popover]') || !event.target.matches(':focus-visible')) return;
    const link = event.target.getBoundingClientRect(), fixed = corner.getBoundingClientRect(), area = box.getBoundingClientRect();
    // Also from the right and bottom edges: the browser does not scroll to a control that is in part on screen.
    // The start of the control stays clear of the fixed column or row.
    const move = (start, end, from, to) => Math.min(start - from - 4, Math.max(end - to + 4, 0));
    // A control in the fixed column or row is on screen in that direction already.
    box.scrollBy({
      left: cell.cellIndex === 0 ? 0 : move(link.left, link.right, fixed.right, area.left + box.clientLeft + box.clientWidth),
      top: cell.closest('thead') ? 0 : move(link.top, link.bottom, fixed.bottom, area.top + box.clientTop + box.clientHeight),
    });
  });
  box.addEventListener('scroll', update, { passive: true });
  box.addEventListener('gridchange', update);
  addEventListener('resize', update);
  update();
})();

// The tools of the grid: search, category filter, model picker, Categories, Transpose, Full screen, the group toggle of the
// models, and the team sizes of an eval. Each control has its state in one object, and apply() shows the grid from it, so a
// control keeps its state when another control changes. Without this script the tools stay hidden and the grid shows all rows.
(() => {
  const frame = document.querySelector('.frame');
  if (!frame) return;
  const box = frame.querySelector('.scroll'), table = frame.querySelector('table'), tools = frame.querySelector('.tools');
  const control = name => tools.querySelector(`[data-act=${name}]`);
  const [search, category, dev, pick, cats, flip, full] = ['search', 'category', 'dev', 'pick', 'cats', 'flip', 'full'].map(control);
  const found = tools.querySelector('.found');
  const head = table.tHead.rows[0], body = table.tBodies[0], foot = table.tFoot.rows[0];
  const [corner, ...models] = head.cells;
  const [coverHead, ...cover] = foot.cells;
  const state = { query: '', cats: false, expanded: true, pick: 0 };
  const lines = [];
  for (const row of body.rows) {
    const [label, ...cells] = row.cells;
    const line = { row, label, cells, cat: row.dataset.cat, name: row.dataset.name || '', kind: row.classList.contains('catrow'),
                   parent: null, subs: [], open: false, shown: true };
    if (row.classList.contains('size')) {
      line.parent = lines.filter(other => !other.parent).pop();
      line.parent.subs.push(line);
      for (const cell of [label, ...cells]) cell.classList.add('sub');
    }
    lines.push(line);
  }
  const modelRows = models.map(() => document.createElement('tr'));
  // Says "selected" to a screen reader, for the model that the picker marks.
  const flags = models.map(model => {
    const flag = document.createElement('span');
    flag.className = 'visually-hidden';
    flag.textContent = ' (selected)';
    model.append(flag);
    return flag;
  });
  const flipped = () => box.classList.contains('flipped');
  // A developer filter shows every model of that developer, collapsed or not.
  const modelOn = i => (!dev.value || models[i].dataset.dev === dev.value) && (state.expanded || i === state.pick || !!dev.value);

  // Lower case, no accents, words of letters and digits.
  const plain = text => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  // Every word of the query must be in the name. A word of fewer than 4 characters must start a word of the name.
  const matches = (name, words) => {
    const text = plain(name);
    return words.every(word => word.length >= 4 ? text.includes(word) : (' ' + text).includes(' ' + word));
  };

  // The tip of a control: its own text, or the text of its other state.
  const setTip = (node, on) => { node.dataset.tip = on && node.dataset.tipOn ? node.dataset.tipOn : node.dataset.tipOff; };
  for (const node of [cats, full]) node.dataset.tipOff = node.dataset.tip;

  // The toggle of the model group, in the corner: it expands to all models or collapses to the selected one.
  const group = document.createElement('button');
  group.type = 'button';
  group.className = 'group';
  const groupName = document.createElement('span'), more = document.createElement('span'), chevron = document.createElement('span');
  groupName.className = 'gname';
  groupName.textContent = 'Models';
  more.className = 'gmore';
  chevron.className = 'chev';
  group.append(groupName, more, chevron);
  corner.append(group);

  // Shows the rows, columns and marks of the state. Hidden cells stay in the table, so no value is lost.
  function apply() {
    const words = plain(state.query).split(' ').filter(Boolean);
    let match = 0, total = 0;
    for (const line of lines) {
      const inCategory = !category.value || line.cat === category.value;
      const ofKind = line.kind === state.cats;
      const named = matches(line.name, words);
      line.shown = ofKind && inCategory && named && (!line.parent || line.parent.open);
      if (ofKind && inCategory && !line.parent) { total++; if (named) match++; }
    }
    models.forEach((model, i) => {
      const mark = state.expanded && i === state.pick;
      model.hidden = !flipped() && !modelOn(i);
      modelRows[i].hidden = flipped() && !modelOn(i);
      cover[i].hidden = !modelOn(i);
      model.classList.toggle('picked', mark);
      flags[i].hidden = !mark;
      for (const line of lines) {
        line.cells[i].hidden = flipped() ? !line.shown : !modelOn(i);
        line.cells[i].classList.toggle('picked', mark);
      }
    });
    for (const line of lines) {
      line.row.hidden = !flipped() && !line.shown;
      line.label.hidden = flipped() && !line.shown;
    }
    box.classList.toggle('cats', state.cats);
    corner.querySelector('.corner').textContent = flipped() ? 'Model' : state.cats ? 'Category' : 'Eval';
    cats.setAttribute('aria-pressed', state.cats);
    setTip(cats, state.cats);
    group.setAttribute('aria-expanded', state.expanded);
    group.dataset.tip = state.expanded ? 'Collapse to show the selected model only' : 'Expand to show all models';
    more.textContent = state.expanded ? 'show less' : `+${models.length - 1} more`;
    found.textContent = words.length ? `${match} of ${total} ${state.cats ? 'categories' : 'evals'}` : '';
    box.dispatchEvent(new Event('gridchange'));
  }

  // Moves the same cells to the other axis, so each value keeps its popover.
  function transpose(on) {
    box.classList.toggle('flipped', on);
    flip.setAttribute('aria-pressed', on);
    for (const model of models) model.scope = on ? 'row' : 'col';
    for (const line of lines) line.label.scope = on ? 'col' : 'row';
    if (on) {
      head.replaceChildren(corner, ...lines.map(line => line.label), coverHead);
      modelRows.forEach((row, i) => row.replaceChildren(models[i], ...lines.map(line => line.cells[i]), cover[i]));
      body.replaceChildren(...modelRows);
    } else {
      head.replaceChildren(corner, ...models);
      for (const line of lines) line.row.replaceChildren(line.label, ...line.cells);
      body.replaceChildren(...lines.map(line => line.row));
      foot.replaceChildren(coverHead, ...cover);
    }
    table.tFoot.hidden = on;
  }

  function fill(on) {
    frame.classList.toggle('full', on);
    document.documentElement.classList.toggle('full-open', on);
    full.textContent = on ? 'Exit full screen' : 'Full screen';
    setTip(full, on);
    // The page behind the layer takes no focus and no clicks.
    for (let node = frame; node !== document.body; node = node.parentElement) {
      for (const other of node.parentElement.children) if (other !== node) other.inert = on;
    }
    box.dispatchEvent(new Event('gridchange'));
  }

  const start = () => { box.scrollLeft = 0; box.scrollTop = 0; apply(); };
  search.addEventListener('input', () => { state.query = search.value; start(); });
  category.addEventListener('change', start);
  dev.addEventListener('change', start);
  pick.addEventListener('change', () => { state.pick = Number(pick.value); start(); });
  cats.addEventListener('click', () => { state.cats = !state.cats; start(); });
  group.addEventListener('click', () => { state.expanded = !state.expanded; start(); });
  flip.addEventListener('click', () => { transpose(!flipped()); start(); });
  full.addEventListener('click', () => fill(!frame.classList.contains('full')));
  // The tip of a control shows on hover and on keyboard focus, and goes on a press, a key or a scroll.
  const tip = document.createElement('div');
  tip.className = 'tip';
  tip.id = 'grid-tip';
  tip.setAttribute('role', 'tooltip');
  tip.hidden = true;
  frame.append(tip);
  let tipFor = null;
  const hideTip = () => {
    if (tipFor) tipFor.removeAttribute('aria-describedby');
    tipFor = null;
    tip.hidden = true;
  };
  const showTip = event => {
    const target = event.target.closest && event.target.closest('[data-tip]');
    if (!target || !target.dataset.tip || target === tipFor) return;
    hideTip();
    tipFor = target;
    tip.textContent = target.dataset.tip;
    tip.hidden = false;
    const at = target.getBoundingClientRect();
    tip.style.top = `${at.bottom + 6}px`;
    tip.style.left = `${Math.max(8, Math.min(at.left, innerWidth - tip.offsetWidth - 8))}px`;
    target.setAttribute('aria-describedby', tip.id);
  };
  for (const type of ['mouseover', 'focusin']) frame.addEventListener(type, showTip);
  for (const type of ['mouseout', 'focusout', 'click', 'wheel']) frame.addEventListener(type, hideTip);
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    hideTip();
    // With an open popover, Escape closes the popover only. In the search box with text it clears the box only.
    if (frame.classList.contains('full') && !document.querySelector(':popover-open') && !(event.target === search && search.value)) fill(false);
  });
  box.addEventListener('scroll', hideTip, { passive: true });

  for (const line of lines.filter(line => line.subs.length)) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'sizes';
    button.textContent = `Sizes (${line.subs.length})`;
    button.setAttribute('aria-expanded', false);
    button.addEventListener('click', () => {
      line.open = !line.open;
      button.setAttribute('aria-expanded', line.open);
      apply();
    });
    line.label.append(button);
  }
  tools.hidden = false;
  apply();
})();
