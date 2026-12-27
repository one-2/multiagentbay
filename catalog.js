// Lists the entries of one catalogue, with the sidebar filter panels of GlassBay catalogs.js. The page names the catalogue in body[data-catalog].
// Entry text is data: it only goes into text nodes. The only innerHTML is icon markup that this file builds from its own fixed glyphs.
const el = (tag, text, attrs = {}) => {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
};
const cls = (tag, text, name) => el(tag, text, name ? { class: name } : {});

// GB 264: the name in `names` that `text` spells, ignoring case and outer spaces. Else ''. A name stays as the data spells it.
function pickName(names, text) {
  const t = String(text == null ? '' : text).trim().toLowerCase();
  return t && names.find(n => n.toLowerCase() === t) || '';
}

// Same text as metrics.lines() in scripts/metrics.py. A missing value gives no text, never 0.
const SHORT = { 'GitHub REST API': 'GitHub', 'Semantic Scholar Graph API': 'Semantic Scholar' };
const num = n => n.toLocaleString('en-US');
function countText(m) {
  const out = [];
  if (m.stars && !m.stars.folder) out.push(`Repository stars: ${num(m.stars.value)} (${SHORT[m.stars.source]}, read ${m.stars.read}${m.stars.shared_by > 1 ? `; the repository holds ${m.stars.shared_by} entries` : ''})`);
  if (m.citations) out.push(`Paper citations: ${num(m.citations.value)} (${SHORT[m.citations.source]}, read ${m.citations.read}${m.citations.shared_by > 1 ? `; the paper is the source of ${m.citations.shared_by} entries` : ''})`);
  return out.join(' · ');
}
// Sort orders of the list. A blank value sorts last. Ties keep the order of the data.
const SORTS = {
  stars: e => e.metrics && e.metrics.stars && !e.metrics.stars.folder ? e.metrics.stars.value : null,
  citations: e => e.metrics && e.metrics.citations ? e.metrics.citations.value : null
};
function sorted(list, key) {
  if (!Object.hasOwn(SORTS, key)) return list;
  const value = SORTS[key];
  return list.map((e, i) => [e, i, value(e)]).sort((a, b) => (a[2] === null) - (b[2] === null) || (b[2] ?? 0) - (a[2] ?? 0) || a[1] - b[1]).map(x => x[0]);
}

function card(e) {
  const item = el('li', undefined, { id: e.id });
  const title = el('h2');
  title.append(el('a', e.name, { href: `entry-${e.catalog}-${e.id}.html` }));
  item.append(title, el('p', [e.kind, ...e.tags].join(' · '), { class: 'meta' }), el('p', e.behavior));
  const counts = countText(e.metrics || {});
  if (counts) item.append(el('p', counts, { class: 'meta counts' }));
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
  const $ = id => document.getElementById(id);
  const catalog = document.body.dataset.catalog;
  const reply = await fetch(`data/${catalog}.json`);
  if (!reply.ok) throw new Error(reply.status);
  const { entries: all, spec, enums = {} } = await reply.json();
  const params = new URLSearchParams(location.search);
  const KEYS = ['type', 'kind', 'measures', 'modality', 'format', 'rows', 'inference', 'subject', 'base', 'evaluator', 'threat', 'stage', 'oversight', 'output', 'setting', 'updates', 'params', 'group', 'agents', 'relationship', 'system_type', 'validated_on', 'execution'];
  const state = { q: params.get('q') || '', groupOnly: '', sort: Object.hasOwn(SORTS, params.get('sort')) ? params.get('sort') : '' };
  for (const key of KEYS) state[key] = params.get(key) || '';
  const openGroups = new Set();
  // What one row is. An eval has prompts. A dataset has records.
  const UNIT = { evals: 'prompts', incidents: 'records' }[catalog] || 'rows';
  const slider = ParamsSlider.mount($('params-slider'));
  slider.set(state.params);
  // Row counts, on the Hugging Face size scale.
  const rowsSlider = ParamsSlider.mount($('rows-slider'), {
    stops: [0, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9], names: ['<1K', '1K', '10K', '100K', '1M', '10M', '100M', '>1B'],
    name: 'r', noun: UNIT, label: UNIT, any: 'number of ' + UNIT
  });
  rowsSlider.set(state.rows);

  // Text style, as on the Organisms page: sentence case, known acronyms and names in their usual case.
  const WORDS = { ai: 'AI', sae: 'SAE', saes: 'SAEs', llm: 'LLM', json: 'JSON', csv: 'CSV', saelens: 'SAELens', gemma: 'Gemma', granite: 'Granite', inspect: 'Inspect', arrow: 'Arrow', parquet: 'Parquet', cbrn: 'CBRN', pdf: 'PDF', hf: 'HF' };
  const KEEP_HYPHEN = new Set(['input-output', 'model-graded', 'rule-based', 'held-out', 'multi-turn', 'open-ended', 'time-series', 'model-written']);
  function nice(value) {
    const text = String(value).replace(/[a-z]+(?:-[a-z]+)*/gi, run => run.split('-').reduce((out, word, i, list) => {
      if (!i) return word;
      return out + (KEEP_HYPHEN.has(list[i - 1].toLowerCase() + '-' + word.toLowerCase()) ? '-' : ' ') + word;
    }, '')).replace(/[A-Za-z]+/g, word => WORDS[word.toLowerCase()] || word);
    return text[0].toUpperCase() + text.slice(1);
  }
  // Chip icons, as on the Organisms page.
  const SVG = {
    '': '<rect x="2" y="2" width="4.5" height="4.5" rx="1"/><rect x="9.5" y="2" width="4.5" height="4.5" rx="1"/><rect x="2" y="9.5" width="4.5" height="4.5" rx="1"/><rect x="9.5" y="9.5" width="4.5" height="4.5" rx="1"/>',
    Model: '<path d="M8 1.5l5.5 3v7L8 14.5l-5.5-3v-7z"/><path d="M2.5 4.5L8 7.5l5.5-3M8 7.5v7"/>',
    Swarm: '<circle cx="4" cy="11" r="2"/><circle cx="12" cy="11" r="2"/><circle cx="8" cy="4.5" r="2"/>',
    other: '<rect x="3" y="3" width="10" height="10" rx="2"/>',
    Agent: '<circle cx="8" cy="5" r="2.6"/><path d="M3 14c0-3 2.2-4.6 5-4.6s5 1.6 5 4.6M8 1.5v.9"/>',
    Classifier: '<path d="M2 3.5h12L9.2 9v4.5l-2.4-1.3V9z"/>',
    Guardrail: '<path d="M8 1.8l5 1.8v4.2c0 3-2.2 5.2-5 6.4-2.8-1.2-5-3.4-5-6.4V3.6z"/><path d="M5.6 8l1.7 1.7L10.6 6.3"/>',
    Benchmark: '<path d="M3 13.5V9M6.5 13.5V5.5M10 13.5V8M13.5 13.5V2.5M2 13.5h12"/>',
    Dataset: '<ellipse cx="8" cy="4" rx="5" ry="2"/><path d="M3 4v8c0 1.1 2.2 2 5 2s5-.9 5-2V4M3 8c0 1.1 2.2 2 5 2s5-.9 5-2"/>',
    Tool: '<path d="M10.5 2.2a3.3 3.3 0 0 0-3 4.4L2.4 11.7a1.4 1.4 0 0 0 2 2l5.1-5.1a3.3 3.3 0 0 0 4.4-3l-2 2-1.8-.5-.5-1.8z"/>',
    Unknown: '<circle cx="8" cy="8" r="5.5"/><path d="M6.2 6.4a1.9 1.9 0 1 1 2.6 1.8c-.5.3-.8.6-.8 1.2M8 11.6v.2"/>',
    any: '<circle cx="8" cy="8" r="5.5" stroke-dasharray="2 2.4"/>'
  };
  // Only icon markup that this file builds from its own fixed glyphs goes into innerHTML. Data never does.
  const TRUSTED_ICONS = new Set();
  const wrapIcon = inner => {
    const markup = '<svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + inner + '</svg>';
    TRUSTED_ICONS.add(markup);
    return markup;
  };
  const svg = name => wrapIcon(SVG[name]);

  // Sidebar glyphs for kinds, modalities and data formats, in the same line style as the chips above.
  // A value with no glyph keeps its emoji (kinds) or a letter.
  const eye = '<path d="M1.5 8S4 3.8 8 3.8 14.5 8 14.5 8 12 12.2 8 12.2 1.5 8 1.5 8z"/><circle cx="8" cy="8" r="2"/>';
  const doc = '<path d="M4 1.8h5.5L13 5.3v8.9H4z"/><path d="M9.5 1.8v3.5H13M6 8.5h5M6 11.3h5"/>';
  const table = '<rect x="2" y="3" width="12" height="10" rx="1.2"/><path d="M2 6.5h12M2 10h12M6.2 3v10"/>';
  const picture = '<rect x="2" y="3" width="12" height="10" rx="1.5"/><circle cx="6" cy="6.8" r="1.2"/><path d="M2.5 12l3.5-3.5 3 3 2-2 2.5 2.5"/>';
  const wave = '<path d="M2.5 6.5v3M5.2 4v8M8 2.5v11M10.8 4.8v6.4M13.5 6.8v2.4"/>';
  const letterT = '<path d="M3 4h10M8 4v9M5.8 13h4.4"/>';
  const ICONS = {
    scheming: eye, deception: '<circle cx="5.8" cy="8" r="3.6"/><circle cx="10.2" cy="8" r="3.6"/>',
    sycophancy: '<path d="M2.5 7h2.8v6.5H2.5zM5.3 7.3L8 2c1.4 0 2 1 1.6 2.3L9.2 6h3.6c.9 0 1.5.8 1.3 1.6l-1 4.6c-.2.8-.8 1.3-1.6 1.3H5.3"/>',
    'reward-hacking': '<circle cx="8" cy="8" r="5.5"/><circle cx="8" cy="8" r="2.2"/>',
    'dangerous-capability': '<path d="M9 1.5L3.5 9H8l-1 5.5L12.5 7H8z"/>',
    miscoordination: '<rect x="2" y="2" width="6" height="6" rx="1"/><rect x="8" y="8" width="6" height="6" rx="1"/>',
    conflict: '<path d="M3 3l10 10M13 3L3 13"/>',
    collusion: '<circle cx="4.5" cy="8" r="2.3"/><circle cx="11.5" cy="8" r="2.3"/><path d="M6.8 8h2.4"/>',
    'information-asymmetries': '<circle cx="7" cy="7" r="4.2"/><path d="M10.2 10.2L14 14"/>',
    'network-effects': '<circle cx="8" cy="3.5" r="1.7"/><circle cx="3.5" cy="12" r="1.7"/><circle cx="12.5" cy="12" r="1.7"/><path d="M7 5l-2.5 5.4M9 5l2.5 5.4M5.2 12h5.6"/>',
    'selection-pressures': '<path d="M2 3h12L9.5 8.6v4.6l-3-1.5V8.6z"/>',
    'destabilising-dynamics': '<path d="M1.5 8c1.5-4.5 3-4.5 4.5 0s3 4.5 4.5 0c.8-2 1.6-2.8 4-2.2"/>',
    'commitment-and-trust': '<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.2 7V5a2.8 2.8 0 0 1 5.6 0v2"/>',
    'emergent-agency': '<path d="M8 14V7.5M8 8c0-3-2-4.5-5-4.5 0 3 2 4.5 5 4.5zM8 10.5c0-2.5 1.8-4 5-4 0 2.5-1.8 4-5 4z"/>',
    'multi-agent-security': '<path d="M8 1.8l5 1.8v4.2c0 3-2.2 5.2-5 6.4-2.8-1.2-5-3.4-5-6.4V3.6z"/>',
    'harmful-compliance': '<path d="M8 2L14.5 13.5h-13zM8 6.5v3.2M8 11.6v.2"/>',
    jailbreak: '<rect x="3" y="7.5" width="10" height="6.5" rx="1.5"/><path d="M5.2 7.5V5.2a2.8 2.8 0 0 1 5.4-1"/>',
    suite: '<rect x="2" y="5" width="12" height="8.5" rx="1.2"/><path d="M6 5V3h4v2M2 8.8h12"/>',
    other: '<circle cx="3.8" cy="8" r=".8"/><circle cx="8" cy="8" r=".8"/><circle cx="12.2" cy="8" r=".8"/>',
    'input-classifier': '<path d="M1.8 8h7M6 5l3 3-3 3M12 3v10"/>',
    'output-classifier': '<path d="M7 8h7.2M11 5l3.2 3-3.2 3M4 3v10"/>',
    'input-output-classifier': '<path d="M3 6h9.5L10.5 4M13 10H3.5L5.5 12"/>',
    'agent-action-monitor': eye, 'safeguard-policy-model': doc,
    'rule-based': '<rect x="1.5" y="5.5" width="13" height="5" rx="1"/><path d="M4.5 5.5v2.4M7 5.5v1.8M9.5 5.5v2.4M12 5.5v1.8"/>',
    sae: '<path d="M3 13V8.5M6.5 13V4M10 13V9.5M13.5 13V6"/>',
    transcoder: '<path d="M2 8h4.5l3-4H14M6.5 8l3 4H14"/>',
    crosscoder: '<path d="M2 4c5 0 5 8 12 8M2 12c5 0 5-8 12-8"/>',
    probe: '<circle cx="11" cy="5" r="2.6"/><path d="M9.1 6.9L3 13"/>',
    'steering-vector': '<path d="M3 13L13 3M13 3H7.2M13 3v5.8"/>',
    circuit: '<rect x="5.5" y="5.5" width="5" height="5" rx=".8"/><path d="M2 6.5h3.5M2 9.5h3.5M10.5 6.5H14M10.5 9.5H14M6.5 2v3.5M9.5 2v3.5M6.5 10.5V14M9.5 10.5V14"/>',
    'incident-database': '<ellipse cx="8" cy="4" rx="5" ry="2"/><path d="M3 4v8c0 1.1 2.2 2 5 2s5-.9 5-2V4M3 8c0 1.1 2.2 2 5 2s5-.9 5-2"/>',
    'incident-list': '<path d="M5.5 4h8.5M5.5 8h8.5M5.5 12h8.5M2 4h.6M2 8h.6M2 12h.6"/>',
    'incident-report': doc,
    'transcript-set': '<path d="M2.5 3h11v7.5H7.6L4.5 13.5v-3h-2z"/>',
    'audit-dataset': '<path d="M2.2 4.2l1.4 1.4L6 3M2.2 10l1.4 1.4L6 8.8M8.5 4.5H14M8.5 10.2H14"/>',
    'deployment-log': '<rect x="1.8" y="3" width="12.4" height="10" rx="1.5"/><path d="M4.5 6.6l2 1.6-2 1.6M8 10.4h3.2"/>',
    propensity: '<path d="M2 13l4-5 3 3 5-7M10 4h4v4"/>',
    capability: '<path d="M3 11a5.5 5.5 0 1 1 10 0M8 11l3-4"/>',
    'control-protocol': '<path d="M2 4.5h12M2 11.5h12"/><circle cx="5.5" cy="4.5" r="1.5"/><circle cx="10.5" cy="11.5" r="1.5"/>',
    mixed: '<circle cx="8" cy="8" r="5.5"/><path d="M8 2.5v11"/>',
    open: '<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.2 7V5a2.8 2.8 0 0 1 5.4-1"/>',
    closed: '<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.2 7V5a2.8 2.8 0 0 1 5.6 0v2"/>',
    none: '<circle cx="8" cy="8" r="5.5"/><path d="M5.5 8h5"/>',
    unknown: '<circle cx="8" cy="8" r="5.5"/><path d="M6.2 6.4a1.9 1.9 0 1 1 2.6 1.8c-.5.3-.8.6-.8 1.2M8 11.6v.2"/>',
    developer: '<path d="M5.5 5L2.5 8l3 3M10.5 5l3 3-3 3"/>',
    'third-party': '<circle cx="5.5" cy="5.5" r="2"/><circle cx="11" cy="6.5" r="1.6"/><path d="M2 13c0-2.5 1.7-4 3.5-4s3.5 1.5 3.5 4M9.5 10.2c.5-.3 1-.4 1.5-.4 1.5 0 2.5 1.2 2.5 3.2"/>',
    government: '<path d="M2 6L8 2.5 14 6zM3.5 7.5v5M6.5 7.5v5M9.5 7.5v5M12.5 7.5v5M2 13.5h12"/>',
    text: letterT, tabular: table, document: doc, image: picture, audio: wave,
    csv: table, parquet: table, imagefolder: picture, audiofolder: wave,
    json: '<path d="M6 2.5c-2 0-2 1-2 2.5s0 2.5-1.5 3c1.5.5 1.5 1.5 1.5 3s0 2.5 2 2.5M10 2.5c2 0 2 1 2 2.5s0 2.5 1.5 3c-1.5.5-1.5 1.5-1.5 3s0 2.5-2 2.5"/>'
  };
  // A value that does not start with a letter gets a glyph: a digit in the icon place reads as a count.
  const letter = value => {
    if (!/^\p{L}/u.test(value)) {
      const glyph = cls('b', null, 'ico');
      glyph.innerHTML = svg('other');
      return glyph;
    }
    const icon = cls('b', value[0].toUpperCase(), 'ico letter');
    icon.style.setProperty('--c', 'hsl(' + ([...value].reduce((h, ch) => h * 31 + ch.charCodeAt(0), 7) % 360) + ' 55% 48%)');
    return icon;
  };

  // Kind chips, in the order of spec.kind_groups. Every entry has one kind, so the counts add up to All.
  function kindOptions() {
    const used = k => all.some(e => e.kind === k);
    const chip = k => [k, nice(k), spec.kind_emoji[k]];
    const groups = spec.kind_groups;
    if (!groups) return [['', 'All', svg('')], ...Object.keys(spec.kinds).filter(used).map(chip)];
    return [['', 'All', svg('')], ...groups.filter(g => g.kinds.some(used)).flatMap(g => g.kinds.filter(used).map(chip))];
  }

  // A filter from a getter. get(entry) returns the entry's values. An entry with no value gets the fallback label,
  // so the labels cover all entries.
  // known lists every value the spec allows, so a value with no entry still shows with a count of 0.
  const facet = (key, title, cls, get, known = [], extra = {}, fallback = 'unknown') => {
    const valuesOf = e => get(e).length ? get(e) : [fallback];
    return {
      key, title, cls,
      options: () => {
        const list = [...new Set([...known, ...all.flatMap(valuesOf)])];
        return [['', 'Any', svg('any')], ...list.map(v => [v, (extra.labels || {})[v] || nice(v)])];
      },
      test: (e, v) => valuesOf(e).includes(v),
      ...extra
    };
  };
  const subjectsOf = e => e.subjects || [];
  // One filter per name the catalog lists in spec.filters. Type shows first, as on the Organisms page.
  // Each option is [value, label, icon]. The first option is the "All" or "Any" chip.
  // Subject filter. A catalogue can list hundreds of subject models, so the chips show the names that at least two entries share,
  // most common first, at most SUBJECT_CHIPS. Any other subject is found with the type-ahead box under the chips (GB 264).
  const SUBJECT_CHIPS = 20;
  const subjectNames = e => [...new Set(subjectsOf(e).map(s => s.canonical || s.name).filter(n => n && n.toLowerCase() !== 'unknown'))];
  const topNames = (namesOf, key, title, search) => ({
    key, title, cls: 'c-art',
    options: () => {
      const counts = new Map();
      for (const e of all) for (const n of namesOf(e)) counts.set(n, (counts.get(n) || 0) + 1);
      const top = [...counts].filter(([, n]) => n >= 2).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, SUBJECT_CHIPS);
      // GB 224: a ?subject= from an entry page can name a subject outside the list. It stays as one chip, so the filter stays visible and clearable.
      if (state.subject && !top.some(([n]) => n === state.subject)) top.push([state.subject, 0]);
      return [['', 'Any', svg('any')], ...top.map(([n]) => [n, n])];
    },
    test: (e, v) => namesOf(e).includes(v),
    // GB 264: type-ahead over every name. The chips show only the common ones.
    allNames: search ? () => [...new Set(all.flatMap(namesOf))].sort((a, b) => a.localeCompare(b)) : null
  });
  // GB 312: "Subject" read as a search topic. The title says what it is, and a help mark explains it.
  const subjectFilter = { ...topNames(subjectNames, 'subject', 'Model tested', true), note: ['The models or systems this entry tests, covers or was run on. Other models are in the search box.'] };
  const baseFilter = topNames(e => e.base_model ? [e.base_model] : [], 'base', 'Base model');
  // GB 206, GB 313: swarm filters. Agents uses count buckets; >100 and >1,000 show only when entries match them.
  const AGENT_BUCKETS = [['2 to 5', 2, 5], ['6 to 20', 6, 20], ['21 to 100', 21, 100], ['Over 100', 101, Infinity], ['Over 1,000', 1001, Infinity]];
  const agentBuckets = e => {
    const a = e.swarm && e.swarm.agents;
    if (a == null) return [];
    const lo = typeof a === 'number' ? a : a.min, hi = typeof a === 'number' ? a : a.max;
    return AGENT_BUCKETS.filter(([, from, to]) => hi >= from && lo <= to).map(b => b[0]);
  };
  const fieldValues = name => ((spec.fields || {})[name] || {}).values;
  // A facet over one details field. A list field gives several values.
  const detail = (name, title, cls, key = name) => facet(key, title, cls, e => [e.details[name] || []].flat(), fieldValues(name));
  const FILTERS = {
    kind: { key: 'kind', title: 'Type', cls: 'c-topic', options: kindOptions, test: (e, v) => e.kind === v },
    type: { key: 'type', title: 'Entry type', cls: 'c-type', options: () => [['', 'All', svg('')], ...(enums.type || []).map(v => [v, v, svg(SVG[v] ? v : 'other')])], test: (e, v) => e.type === v },
    agents: facet('agents', 'Agents', 'c-art', agentBuckets, [], {
      options: () => {
        const used = new Set(all.flatMap(e => agentBuckets(e).length ? agentBuckets(e) : ['unknown']));
        const tail = ['Over 100', 'Over 1,000'].filter(b => used.has(b) || state.agents === b);
        const list = ['2 to 5', '6 to 20', '21 to 100', ...tail, ...(used.has('unknown') ? ['unknown'] : [])];
        return [['', 'Any', svg('any')], ...list.map(v => [v, nice(v), v === 'unknown' ? undefined : svg('Swarm')])];
      }
    }),
    // GB 269, GB 313: Swarm = cooperative and mixed-motive systems directed at a common objective.
    relationship: facet('relationship', 'Relationship', 'c-topic', e => { const o = e.swarm && e.swarm.objectives; return o && o !== 'unknown' ? (o === 'competitive' ? [o] : [o, 'swarm']) : []; }, ['cooperative', 'competitive', 'mixed-motive', 'swarm'], { labels: { swarm: 'Swarm: cooperative or mixed-motive' }, note: ['Swarm: cooperative and mixed-motive systems directed at a common objective.'] }),
    // Issue 74: platform fields. The values of one field are a list, so one entry can match several chips.
    system_type: facet('system_type', 'System type', 'c-topic', e => (e.system_type || {}).values || [], enums.system_type || [], { labels: { unknown: 'Not stated' } }),
    validated_on: facet('validated_on', 'Validated on', 'c-art', e => (e.validated_on || {}).values || [], enums.validated_on || [], { labels: { unknown: 'Not stated' } }),
    execution: facet('execution', 'Execution', 'c-tool', e => (e.execution || {}).values || [], enums.execution || [], { labels: { unknown: 'Not stated' } }),
    measures: detail('measures', 'Measures', 'c-art'),
    modalities: facet('modality', 'Modality', 'c-art', e => e.details.modalities || [], []),
    data_format: facet('format', 'Data format', 'c-art', e => e.details.data_format || [], []),
    inference: facet('inference', 'Inference providers', 'c-tool', e => [...(e.inference || []), ...(e.inference_base || [])], [], { note: ['on Hugging Face'] }, 'none'),
    subject: subjectFilter,
    base_model: baseFilter,
    evaluator: facet('evaluator', 'Evaluator', 'c-tool', e => e.source && e.source.evaluator ? [e.source.evaluator] : [], [], { labels: { unknown: 'Not tagged' } }),
    threat: detail('threat', 'Threat', 'c-topic'),
    stage: detail('stage', 'Stage', 'c-topic'),
    oversight: detail('oversight', 'Oversight', 'c-topic'),
    output: detail('output', 'Output', 'c-art'),
    setting: detail('setting', 'Setting', 'c-topic'),
    updates: detail('updates', 'Updates', 'c-art')
  };
  // The panel order of GlassBay. spec.filters names the panels of this catalogue.
  const ORDER = ['type', 'kind', 'agents', 'relationship', 'system_type', 'validated_on', 'execution', 'measures', 'modalities', 'data_format', 'inference', 'subject', 'base_model', 'evaluator', 'threat', 'stage', 'oversight', 'output', 'setting', 'updates'];
  const shownFilters = ORDER.filter(name => spec.filters.includes(name));
  const useParams = spec.filters.includes('params') && all.some(e => e.params);
  const useRows = spec.filters.includes('rows') && all.some(e => e.details.rows);

  const matchesText = e => {
    const text = [e.name, ...(e.aliases || []), e.behavior, e.kind, ...e.tags].join(' ').toLowerCase();
    return state.q.toLowerCase().split(/\s+/).filter(Boolean).every(w => text.includes(w));
  };
  // Counts on each chip use the other active filters.
  const matches = (e, skip) => shownFilters.every(name => {
    const f = FILTERS[name];
    return f.key === skip || !state[f.key] || f.test(e, state[f.key]);
  }) && (!useParams || slider.matches(e.params || 0)) && (!useRows || rowsSlider.matches(e.details.rows || 0)) && matchesText(e);

  // The URL carries the filters. The #entry-id of a search link stays.
  function sync() {
    const next = new URLSearchParams();
    if (state.q) next.set('q', state.q);
    if (state.sort) next.set('sort', state.sort);
    for (const key of KEYS) if (state[key]) next.set(key, state[key]);
    history.replaceState(null, '', (next.size ? '?' + next : location.pathname) + location.hash);
    // GlassBay hides "Clear all filters" until the form has the class filtered.
    $('catalog-filters').classList.toggle('filtered', Boolean(state.q) || KEYS.some(key => key !== 'group' && state[key]));
  }

  const folded = new Set();
  function renderControls() {
    const box = $('dynamic-filters');
    const focused = box.contains(document.activeElement) ? [document.activeElement.name, document.activeElement.value] : null;
    const side = box.closest('.sidebar') || box;
    const scrolled = side.scrollTop;
    box.replaceChildren();
    for (const name of shownFilters) {
      const filter = FILTERS[name];
      let options = filter.options();
      if (options.length < 3 && !(filter.allNames && filter.allNames().length > 1)) continue; // "All" plus one value: nothing to filter
      if (!options.some(([value]) => value === state[filter.key])) state[filter.key] = '';
      // GB 312: hide an option with a count of 0 (after the other filters). The chosen option stays, so it can be cleared.
      const pool = all.filter(e => matches(e, filter.key));
      const countOf = value => pool.filter(e => !value || filter.test(e, value)).length;
      options = options.filter(([value]) => !value || value === state[filter.key] || countOf(value) > 0);
      if (options.length < 2 && !(filter.allNames && filter.allNames().length > 1)) continue;
      const section = cls('section', null, 'facet');
      // Not a heading: a heading before the page h1 breaks the heading order.
      const title = cls('div', null, 'facet-title');
      title.id = 'facet-' + filter.key;
      section.setAttribute('aria-labelledby', title.id);
      // GB 312: the arrow button folds the group. A folded group shows its chosen option beside the name.
      const fold = cls('button', filter.title, 'facet-fold');
      fold.type = 'button';
      fold.setAttribute('aria-expanded', String(!folded.has(filter.key)));
      fold.onclick = () => { if (!folded.delete(filter.key)) folded.add(filter.key); render(); };
      title.append(fold, ' ');
      const chosen = options.find(([value]) => value && value === state[filter.key]);
      if (chosen && folded.has(filter.key)) title.append(cls('span', chosen[1], 'facet-sel'), ' ');
      section.classList.toggle('folded', folded.has(filter.key));
      if (filter.note) {
        const tip = typeof filter.note === 'string' ? filter.note : filter.note[0];
        const note = cls('span', '?', 'info');
        note.tabIndex = 0;
        note.setAttribute('role', 'img');
        note.setAttribute('aria-label', tip);
        note.dataset.tip = tip;
        title.append(note);
      }
      section.append(title);
      const makeChip = ([value, text, icon]) => {
        const chip = cls('label', null, 'chip ' + filter.cls);
        const input = el('input');
        input.type = 'radio';
        input.name = filter.key;
        input.value = value;
        input.checked = value === state[filter.key];
        let ico;
        if (!(icon && TRUSTED_ICONS.has(icon)) && Object.hasOwn(ICONS, value)) icon = wrapIcon(ICONS[value]);
        if (icon && TRUSTED_ICONS.has(icon)) { ico = cls('b', null, 'ico'); ico.innerHTML = icon; }
        else if (icon) ico = cls('b', icon, 'ico');
        else ico = letter(text);
        const txt = cls('span', text + ' ', 'txt');
        txt.append(cls('i', countOf(value).toLocaleString('en-AU'), 'n'));
        chip.append(input, ico, txt);
        if (filter.key === 'kind' && value) chip.title = spec.kinds[value] || '';
        return chip;
      };
      const groups = filter.key === 'kind' ? spec.kind_groups : null;
      const grouped = groups && state.group === 'mit';
      if (groups) {
        const toggle = cls('button', null, 'group-toggle');
        toggle.append(cls('span', null, 'tick'), 'Group by MIT');
        toggle.type = 'button';
        toggle.setAttribute('aria-pressed', String(grouped));
        toggle.title = 'Group the kinds by MIT AI Risk Repository subdomain';
        toggle.onclick = () => { state.group = grouped ? '' : 'mit'; state.groupOnly = ''; render(); };
        title.append(toggle);
      }
      const chips = cls('div', null, 'chips');
      if (!grouped) {
        for (const option of options) chips.append(makeChip(option));
        section.append(chips);
        if (filter.allNames) {
          const names = filter.allNames();
          const find = cls('input', null, 'group-select');
          find.type = 'search';
          find.placeholder = 'Find one of ' + names.length.toLocaleString('en-AU') + ' models';
          find.setAttribute('aria-label', 'Find a ' + filter.title.toLowerCase());
          find.setAttribute('list', 'names-' + filter.key);
          const list = el('datalist');
          list.id = 'names-' + filter.key;
          for (const n of names) list.append(new Option(n));
          find.onchange = () => { const n = pickName(names, find.value); if (n) { state[filter.key] = n; render(); } };
          section.append(find, list);
        }
      } else {
        chips.append(makeChip(options[0]));
        const byKind = new Map(options.slice(1).map(option => [option[0], option]));
        const used = groups.filter(g => g.kinds.some(k => byKind.has(k)));
        const label = g => (g.mit ? g.mit + ' ' : '') + g.name;
        const select = cls('select', null, 'group-select');
        select.setAttribute('aria-label', 'Show one group');
        select.append(new Option('All groups', ''));
        for (const g of used) select.append(new Option(label(g), g.name));
        if (!used.some(g => g.name === state.groupOnly)) state.groupOnly = '';
        select.value = state.groupOnly;
        select.onchange = () => { state.groupOnly = select.value; render(); };
        section.append(chips, select);
        const list = cls('div', null, 'kind-groups');
        for (const g of used) {
          if (state.groupOnly && g.name !== state.groupOnly) continue;
          const kinds = g.kinds.filter(k => byKind.has(k));
          const count = pool.filter(e => kinds.includes(e.kind)).length;
          const open = Boolean(state.groupOnly) || openGroups.has(g.name) || kinds.includes(state.kind);
          const head = cls('button', null, 'kind-group-head');
          head.type = 'button';
          head.setAttribute('aria-expanded', String(open));
          head.append(el('span', label(g)), cls('i', count.toLocaleString('en-AU'), 'n'));
          const body = cls('div', null, 'chips');
          body.hidden = !open;
          for (const k of kinds) body.append(makeChip(byKind.get(k)));
          head.onclick = () => {
            const now = body.hidden;
            body.hidden = !now;
            head.setAttribute('aria-expanded', String(now));
            if (now) openGroups.add(g.name); else openGroups.delete(g.name);
          };
          list.append(head, body);
        }
        section.append(list);
      }
      section.addEventListener('change', e => { if (e.target.type === 'radio') { state[filter.key] = e.target.value; render(); } });
      box.append(section);
    }
    $('catalog-params').hidden = !useParams;
    $('catalog-rows').hidden = !useRows;
    $('catalog-rows').querySelector('.facet-title').textContent = nice(UNIT);
    side.scrollTop = scrolled;
    if (focused) box.querySelector(`input[name="${focused[0]}"][value="${CSS.escape(focused[1])}"]`)?.focus();
  }

  const count = $('count'), list = $('results'), q = $('q');
  function render() {
    renderControls();
    q.value = state.q;
    const found = all.filter(e => matches(e));
    list.replaceChildren(...sorted(found, state.sort).map(card));
    count.textContent = all.length ? `${found.length} of ${all.length} entries` : 'No entries yet';
    state.params = useParams ? slider.get() : '';
    state.rows = useRows ? rowsSlider.get() : '';
    sync();
  }

  q.addEventListener('input', () => { state.q = q.value; render(); });
  $('sort').value = state.sort;
  $('sort').addEventListener('change', () => { state.sort = $('sort').value; render(); });
  // While a slider is held, keep the filter list and the panels above the slider at their height so a shorter list cannot move the slider.
  for (const id of ['params-slider', 'rows-slider']) {
    $(id).addEventListener('pointerdown', () => {
      const holders = [$('catalog-filters'), $('dynamic-filters')];
      const gap = $(id).parentElement.getBoundingClientRect().top - holders[1].getBoundingClientRect().top;
      holders[0].style.minHeight = holders[0].offsetHeight + 'px';
      holders[1].style.minHeight = gap + 'px';
      const release = () => { for (const holder of holders) holder.style.minHeight = ''; removeEventListener('pointerup', release); removeEventListener('pointercancel', release); };
      addEventListener('pointerup', release);
      addEventListener('pointercancel', release);
    });
    $(id).addEventListener('input', () => { state[id === 'rows-slider' ? 'rows' : 'params'] = (id === 'rows-slider' ? rowsSlider : slider).get(); render(); });
  }
  $('catalog-filters').addEventListener('submit', e => e.preventDefault());
  $('catalog-filters').addEventListener('click', e => {
    if (!e.target.closest('[data-reset]')) return;
    for (const key of KEYS) state[key] = '';
    state.q = '';
    slider.set('');
    rowsSlider.set('');
    render();
  });
  $('filters-toggle').addEventListener('click', () => {
    const open = $('catalog-filters').classList.toggle('open');
    $('filters-toggle').setAttribute('aria-expanded', open);
  });
  // A catalogue with no entry has no panel, so the narrow-screen button has nothing to open.
  $('filters-toggle').hidden = !all.length;
  render();
  // The list loads after the page, so follow a #entry-id link here.
  if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
}

main().catch(() => { document.getElementById('count').textContent = 'Could not load the data'; });
