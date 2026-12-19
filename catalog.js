// Lists the entries of one catalogue. The page names it in body[data-catalog]. Entry text is data: it only goes into text nodes.
const el = (tag, text, attrs = {}) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
};

function card(e) {
  const item = el('li', undefined, { id: e.id });
  item.append(el('h2', e.name), el('p', [e.kind, ...e.tags].join(' · '), { class: 'meta' }), el('p', e.behavior));
  const more = el('details');
  more.append(el('summary', 'Setup, evidence, limitation and links'));
  for (const key of ['setup', 'evidence', 'limitation']) more.append(el('h3', key), el('p', e[key]));
  const links = el('p', undefined, { class: 'links' });
  for (const [label, url] of Object.entries(e.links)) {
    if (url.startsWith('https://')) links.append(el('a', label, { href: url, rel: 'noopener' }), ' ');
  }
  more.append(links);
  item.append(more);
  return item;
}

async function main() {
  const count = document.getElementById('count'), list = document.getElementById('results');
  const q = document.getElementById('q'), kind = document.getElementById('kind');
  const reply = await fetch(`data/${document.body.dataset.catalog}.json`);
  if (!reply.ok) throw new Error(reply.status);
  const { entries } = await reply.json();
  for (const k of [...new Set(entries.map(e => e.kind))].sort()) kind.append(el('option', k, { value: k }));
  const show = () => {
    const words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    const found = entries.filter(e => (!kind.value || e.kind === kind.value)
      && words.every(w => [e.name, e.behavior, e.kind, ...e.tags].join(' ').toLowerCase().includes(w)));
    list.replaceChildren(...found.map(card));
    count.textContent = entries.length ? `${found.length} of ${entries.length} entries` : 'No entries yet';
  };
  q.form.addEventListener('submit', event => event.preventDefault());
  q.addEventListener('input', show);
  kind.addEventListener('change', show);
  show();
  // The list loads after the page, so follow a #entry-id link here.
  if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
}

main().catch(() => { document.getElementById('count').textContent = 'Could not load the data'; });
