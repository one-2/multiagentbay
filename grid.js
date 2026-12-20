// The model grid: says which model columns are on screen, and scrolls to the other models.
(() => {
  const box = document.querySelector('.scroll');
  const heads = box ? [...box.querySelectorAll('thead th')] : [];
  const corner = heads.shift();
  if (!heads.length) return;

  const make = (tag, attrs, text) => {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text) node.textContent = text;
    return node;
  };
  const pager = make('span', { class: 'pager' });
  const status = make('span', { role: 'status' });
  const buttons = [[-1, 'Previous models', '‹'], [1, 'Next models', '›']]
    .map(([step, label, sign]) => make('button', { type: 'button', 'data-step': step, 'aria-label': label }, sign));
  pager.append(status, ...buttons);
  corner.append(pager);

  // The first and last model (from 1) with at least half of its column right of the fixed eval column.
  function shown() {
    const left = corner.getBoundingClientRect().right, right = box.getBoundingClientRect().left + box.clientLeft + box.clientWidth;
    const seen = heads.map((head, i) => {
      const r = head.getBoundingClientRect();
      return Math.min(r.right, right) - Math.max(r.left, left) >= r.width / 2 ? i + 1 : 0;
    }).filter(Boolean);
    return seen.length ? [seen[0], seen[seen.length - 1]] : [1, 1];
  }

  function update() {
    const end = box.scrollWidth - box.clientWidth;
    pager.hidden = end <= 1;
    if (pager.hidden) return;
    const [first, last] = shown();
    const text = (first === last ? `Model ${first}` : `Models ${first}–${last}`) + ` of ${heads.length}`;
    if (status.textContent !== text) status.textContent = text;
    buttons[0].disabled = box.scrollLeft <= 1;
    buttons[1].disabled = box.scrollLeft >= end - 1;
  }

  for (const button of buttons) {
    button.addEventListener('click', () => {
      const [first, last] = shown();
      box.scrollBy({ left: Number(button.dataset.step) * (last - first + 1) * heads[0].getBoundingClientRect().width });
    });
  }
  // The browser does not know that the fixed row and column cover part of the box. Keep a focused link clear of them.
  box.addEventListener('focusin', event => {
    if (!event.target.closest('tbody')) return;
    const link = event.target.getBoundingClientRect(), fixed = corner.getBoundingClientRect();
    box.scrollBy({ left: Math.min(link.left - fixed.right - 4, 0), top: Math.min(link.top - fixed.bottom - 4, 0) });
  });
  box.addEventListener('scroll', update, { passive: true });
  addEventListener('resize', update);
  update();
})();
