// The model grid: says which columns are on screen, and scrolls to the other columns.
(() => {
  const box = document.querySelector('.scroll');
  const all = box ? [...box.querySelectorAll('thead th')] : [];
  const corner = all[0];
  if (all.length < 2) return;
  // The columns change: the tools swap models and evals, and hide columns.
  const columns = () => [...box.querySelectorAll('thead th')].slice(1).filter(head => !head.hidden);
  const noun = () => box.classList.contains('flipped') ? 'eval' : 'model';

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
    const heads = columns(), name = noun();
    buttons[0].setAttribute('aria-label', `Previous ${name}s`);
    buttons[1].setAttribute('aria-label', `Next ${name}s`);
    const end = box.scrollWidth - box.clientWidth;
    pager.hidden = end <= 1;
    if (pager.hidden) return;
    const [first, last] = shown(heads);
    const Name = name === 'eval' ? 'Eval' : 'Model';
    const text = (first === last ? `${Name} ${first}` : `${Name}s ${first}–${last}`) + ` of ${heads.length}`;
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

// The tools of the grid: category filter, transpose, full screen, and the team sizes of an eval.
// Without this script the tools stay hidden and the grid shows all rows.
(() => {
  const frame = document.querySelector('.frame');
  if (!frame) return;
  const box = frame.querySelector('.scroll'), table = frame.querySelector('table'), tools = frame.querySelector('.tools');
  const category = tools.querySelector('select');
  const flip = tools.querySelector('[data-act=flip]'), full = tools.querySelector('[data-act=full]');
  const head = table.tHead.rows[0], body = table.tBodies[0], foot = table.tFoot.rows[0];
  const [corner, ...models] = head.cells;
  const [coverHead, ...cover] = foot.cells;
  const lines = [];
  for (const row of body.rows) {
    const [label, ...cells] = row.cells;
    const line = { row, label, cells, cat: row.dataset.cat, parent: null, subs: [], open: false };
    if (row.classList.contains('size')) {
      line.parent = lines.filter(other => !other.parent).pop();
      line.parent.subs.push(line);
      for (const cell of [label, ...cells]) cell.classList.add('sub');
    }
    lines.push(line);
  }
  const modelRows = models.map(() => document.createElement('tr'));
  const flipped = () => box.classList.contains('flipped');

  // Hides the rows (transposed: the columns) of other categories and of closed team sizes.
  function apply() {
    for (const line of lines) {
      const shown = (!category.value || line.cat === category.value) && (!line.parent || line.parent.open);
      line.row.hidden = !flipped() && !shown;
      for (const cell of [line.label, ...line.cells]) cell.hidden = flipped() && !shown;
    }
    box.dispatchEvent(new Event('gridchange'));
  }

  // Moves the same cells to the other axis, so each value keeps its popover.
  function transpose(on) {
    box.classList.toggle('flipped', on);
    flip.setAttribute('aria-pressed', on);
    corner.querySelector('.corner').textContent = on ? 'Model' : 'Eval';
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
    // The page behind the layer takes no focus and no clicks.
    for (let node = frame; node !== document.body; node = node.parentElement) {
      for (const other of node.parentElement.children) if (other !== node) other.inert = on;
    }
    box.dispatchEvent(new Event('gridchange'));
  }

  const start = () => { box.scrollLeft = 0; box.scrollTop = 0; apply(); };
  category.addEventListener('change', start);
  flip.addEventListener('click', () => { transpose(!flipped()); start(); });
  full.addEventListener('click', () => fill(!frame.classList.contains('full')));
  document.addEventListener('keydown', event => {
    // With an open popover, Escape closes the popover only.
    if (event.key === 'Escape' && frame.classList.contains('full') && !document.querySelector(':popover-open')) fill(false);
  });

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
