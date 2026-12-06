import * as maplibregl from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
import 'maplibre-gl/dist/maplibre-gl.css';
import './style.css';
import { loadCells } from './cells';
import { buildDefs, cellState, defaultCriteria, failures, fromQuery, S, toQuery, valueKey, type Category, type Cell, type CriterionDef } from './state';

type Meta = { categories: Category[]; sources: Record<string, string> };
type Fc = { type: 'FeatureCollection'; features: { properties: Cell }[] };

const EXCL_LABELS: Record<string, string> = {
  major_road: 'grand axe routier',
  informal_housing: 'habitat informel (proxy recensement)',
  no_road_access: "pas d'accès routier",
};
// Resolve a CSS variable to rgb() through a 1-px canvas, so MapLibre also gets colours built with color-mix().
const probe = document.body.appendChild(document.createElement('i'));
const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true })!;
const css = (name: string) => {
  probe.style.color = `var(${name})`;
  ctx.clearRect(0, 0, 1, 1);
  ctx.fillStyle = getComputedStyle(probe).color;
  ctx.fillRect(0, 0, 1, 1);
  const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data;
  return `rgb(${r}, ${g}, ${b})`;
};
const fmt = (v: number | string | null | undefined, unit = '') =>
  v == null || v === '' ? 'inconnu' : `${typeof v === 'number' ? v.toLocaleString('fr-FR') : v}${unit ? ' ' + unit : ''}`;
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

type Territory = { dep: string; name: string; region?: string; center: [number, number]; zoom: number };
const territories = (await fetch('territories.json').then((r) => r.json())) as Territory[];
const params = new URLSearchParams(location.search);
const territory = territories.find((t) => t.dep === params.get('dep')) ?? territories[0];
const dir = territory.dep;
// Per-territory title, description and canonical URL: each ?dep= page is indexed on its own.
document.title = `Où vivre en ${territory.name} (${territory.dep}) ? Carte des temps de trajet et prix immobiliers`;
document.querySelector('meta[name="description"]')?.setAttribute('content',
  `Où habiter en ${territory.name} : temps de trajet en voiture vers écoles, collèges, lycées, médecins et commerces, prix immobiliers DVF et indicateurs de quartier, carré par carré.`);
document.querySelector('link[rel="canonical"]')?.setAttribute('href',
  new URL(`?dep=${encodeURIComponent(territory.dep)}`, 'https://yoransys.github.io/ou-vivre/').href);

// ---------- territory picker: searchable list (name, department code or region) ----------
const fold = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const byRegion = [...territories].sort((a, b) =>
  (a.region ?? '').localeCompare(b.region ?? '', 'fr') || a.name.localeCompare(b.name, 'fr'));
const picker = document.getElementById('territory') as HTMLInputElement;
const terrList = document.getElementById('terr-list') as HTMLUListElement;
let shown: Territory[] = [];
let active = -1;
picker.value = territory.name;
picker.size = Math.max(6, territory.name.length + 1);
function openList(q: string) {
  const f = fold(q.trim());
  shown = byRegion.filter((t) => !f || [t.name, t.dep, t.region ?? ''].some((x) => fold(x).includes(f)));
  active = shown.length ? 0 : -1;
  renderList();
}
function renderList() {
  terrList.innerHTML = shown.length
    ? shown.map((t, i) => `<li role="option" id="terr-${t.dep}" data-dep="${t.dep}" aria-selected="${i === active}"${i === active ? ' class="active"' : ''}>
        ${esc(t.name)} (${t.dep})${t.region && t.region !== t.name ? `<span class="muted"> · ${esc(t.region)}</span>` : ''}</li>`).join('')
    : '<li class="muted">Aucun territoire</li>';
  picker.setAttribute('aria-expanded', 'true');
  if (active >= 0) picker.setAttribute('aria-activedescendant', `terr-${shown[active].dep}`);
  else picker.removeAttribute('aria-activedescendant');
  terrList.querySelector('.active')?.scrollIntoView({ block: 'nearest' });
}
function closeList() {
  terrList.innerHTML = '';
  picker.setAttribute('aria-expanded', 'false');
  picker.removeAttribute('aria-activedescendant');
}
function choose(t: Territory) {
  closeList();
  if (t.dep === dir) { picker.value = territory.name; return; }
  // Reload on the other territory, keeping the criteria in the URL.
  const q = new URLSearchParams(location.search);
  q.set('dep', t.dep);
  q.delete('hide');
  location.search = q.toString();
}
picker.addEventListener('focus', () => { picker.select(); openList(''); });
picker.addEventListener('input', () => openList(picker.value));
picker.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    if (picker.getAttribute('aria-expanded') !== 'true') return openList(picker.value);
    if (shown.length) { active = (active + (e.key === 'ArrowDown' ? 1 : shown.length - 1)) % shown.length; renderList(); }
  } else if (e.key === 'Enter') {
    e.preventDefault();
    if (shown[active]) choose(shown[active]);
  } else if (e.key === 'Escape') {
    closeList();
    picker.value = territory.name;
    picker.blur();
  }
});
terrList.addEventListener('mousedown', (e) => {
  e.preventDefault(); // keep focus so blur does not close the list before the click
  const li = (e.target as HTMLElement).closest<HTMLElement>('[data-dep]');
  if (li) choose(territories.find((t) => t.dep === li.dataset.dep)!);
});
picker.addEventListener('blur', () => { closeList(); picker.value = territory.name; });
const [meta, data, pois] = await Promise.all([
  fetch(`${dir}/meta.json`).then((r) => r.json() as Promise<Meta>),
  loadCells(dir) as Promise<Fc>,
  fetch(`${dir}/pois.geojson`).then((r) => (r.ok ? r.json() : { type: 'FeatureCollection', features: [] })),
]);
// One colour per category, cycled from the design-system palette (categories are config-driven).
const POI_PALETTE = ['--poi-1', '--poi-2', '--poi-3', '--poi-4', '--poi-5', '--poi-6', '--poi-7', '--poi-8', '--poi-9'];
const poiVar = (i: number) => POI_PALETTE[i % POI_PALETTE.length];
const catLabel = Object.fromEntries(meta.categories.map((c) => [c.id, c.label]));
maplibregl.setWorkerUrl(workerUrl);
const defs = buildDefs(meta.categories);
let { crit, showExcluded } = fromQuery(location.search, defs);
// POI types hidden by the user, kept in the URL as hide=a,b (independent from the criteria).
const poiHidden = new Set((params.get('hide') ?? '').split(',').filter(Boolean));
const query = () => `dep=${dir}&` + toQuery(crit, showExcluded) + (poiHidden.size ? `&hide=${[...poiHidden].join(',')}` : '');

// ---------- controls ----------
const form = document.getElementById('controls') as HTMLFormElement;
const status = document.getElementById('status')!;

const short = (c: Category) => c.short || c.label[0];
const marker = (i: number) => `<i class="poi-marker" style="background:var(${poiVar(i)})">${esc(short(meta.categories[i]))}</i>`;
function row(d: CriterionDef): string {
  const c = crit[d.key];
  const bound = d.dir === 'max' ? 'max' : 'min';
  const ci = meta.categories.findIndex((x) => `t_${x.id}` === d.key);
  return `<label class="row${c.on ? '' : ' off'}" data-key="${d.key}">
    <span><input type="checkbox" ${c.on ? 'checked' : ''}> ${ci < 0 ? '' : marker(ci)}${esc(d.label)} (${bound})</span>
    <output>${fmt(c.v, d.unit)}</output>
    <input type="range" min="${d.min}" max="${d.max}" step="${d.step}" value="${c.v}">
    ${d.levels ? `<span class="lvl">réussite au bac ≥ <select>${['', ...d.levels].map((l) =>
      `<option value="${l}" ${String(c.lvl ?? '') === String(l) ? 'selected' : ''}>${l ? `${l} %` : 'indifférente'}</option>`).join('')}</select></span>` : ''}
  </label>`;
}
const timeDefs = defs.filter((d) => d.key.startsWith('t_'));
const otherDefs = defs.filter((d) => !d.key.startsWith('t_'));
const renderForm = () => (form.innerHTML = `
  <fieldset><legend>Temps en voiture</legend>${timeDefs.map(row).join('')}</fieldset>
  <fieldset><legend>Prix et quartier</legend>${otherDefs.map(row).join('')}</fieldset>
  <fieldset><label><input type="checkbox" id="showExcl" ${showExcluded ? 'checked' : ''}> Afficher les cellules exclues</label></fieldset>
  <fieldset id="pois-ctl"><legend>Points d'intérêt</legend>
    <label class="poi-all"><input type="checkbox" id="poiAll"> Tout afficher</label>
    ${meta.categories.map((c, i) => `<label class="poi-row"><input type="checkbox" data-poi="${c.id}" ${poiHidden.has(c.id) ? '' : 'checked'}> ${marker(i)}${esc(c.label)}</label>`).join('')}
  </fieldset>`);
const syncPoiAll = () => {
  const poiAll = document.getElementById('poiAll') as HTMLInputElement;
  poiAll.checked = poiHidden.size === 0;
  poiAll.indeterminate = poiHidden.size > 0 && poiHidden.size < meta.categories.length;
};
renderForm();
syncPoiAll();

form.addEventListener('input', (e) => {
  const t = e.target as HTMLInputElement;
  if (t.id === 'poiAll' || t.dataset.poi) {
    if (t.id === 'poiAll') meta.categories.forEach((c) => (t.checked ? poiHidden.delete(c.id) : poiHidden.add(c.id)));
    else if (t.checked) poiHidden.delete(t.dataset.poi!);
    else poiHidden.add(t.dataset.poi!);
    form.querySelectorAll<HTMLInputElement>('[data-poi]').forEach((x) => (x.checked = !poiHidden.has(x.dataset.poi!)));
    syncPoiAll();
    history.replaceState(null, '', '?' + query());
    applyPois();
    return;
  }
  if (t.id === 'showExcl') showExcluded = t.checked;
  else {
    const lbl = t.closest<HTMLElement>('[data-key]')!;
    const d = defs.find((x) => x.key === lbl.dataset.key)!;
    const c = crit[d.key];
    if (t.type === 'checkbox') c.on = t.checked;
    else if (t.tagName === 'SELECT') c.lvl = Number(t.value) || undefined;
    else c.v = Number(t.value);
    lbl.classList.toggle('off', !c.on);
    lbl.querySelector('output')!.textContent = fmt(c.v, d.unit);
  }
  history.replaceState(null, '', '?' + query());
  scheduleApply();
});

// Reset: default criteria, excluded cells hidden, all POI types shown, search cleared. Keeps territory and view.
document.getElementById('reset')!.addEventListener('click', () => {
  crit = defaultCriteria(defs);
  showExcluded = false;
  poiHidden.clear();
  renderForm();
  syncPoiAll();
  searchInput.value = '';
  hitList.innerHTML = '';
  pin.remove();
  history.replaceState(null, '', '?' + query());
  applyPois();
  scheduleApply();
});

// ---------- map ----------
const map = new maplibregl.Map({
  container: 'map',
  style: 'https://tiles.openfreemap.org/styles/positron',
  center: territory.center,
  zoom: territory.zoom,
});
map.addControl(new maplibregl.NavigationControl(), 'top-right');

// ---------- address search (IGN Géoplateforme geocoder, Base Adresse Nationale) ----------
type Hit = { label: string; center: [number, number] };
const GEOCODER = 'https://data.geopf.fr/geocodage/search';
const MIN_SCORE = 0.5;
const searchForm = document.getElementById('search') as HTMLFormElement;
const searchInput = searchForm.querySelector('input')!;
const hitList = document.getElementById('hits') as HTMLUListElement;
const pin = new maplibregl.Marker({ color: css('--accent') });
let hits: Hit[] = [];
let searchTimer = 0;
async function geocode(q: string): Promise<Hit[]> {
  const [lon, lat] = territory.center;
  // The geocoder has no department filter: the department code in the query plus a location bias
  // bring the territory's addresses forward, then the citycode filter drops the rest.
  const url = `${GEOCODER}?q=${encodeURIComponent(`${q} ${dir}`)}&limit=20&lat=${lat}&lon=${lon}`;
  const r = await fetch(url);
  if (!r.ok) throw new Error(`géocodeur ${r.status}`);
  const j = (await r.json()) as { features: { properties: { label: string; citycode?: string; score: number }; geometry: { coordinates: [number, number] } }[] };
  // Keep addresses of the current territory (INSEE commune code starts with the department).
  // Below MIN_SCORE the geocoder returns fuzzy guesses (nonsense input scores ~0.3, real addresses >= 0.6).
  return j.features.filter((f) => f.properties.citycode?.startsWith(dir) && f.properties.score >= MIN_SCORE).slice(0, 5)
    .map((f) => ({ label: f.properties.label, center: f.geometry.coordinates }));
}
function goTo(h: Hit) {
  searchInput.value = h.label;
  hitList.innerHTML = '';
  pin.setLngLat(h.center).addTo(map);
  map.flyTo({ center: h.center, zoom: 15 });
}
searchInput.addEventListener('input', () => {
  clearTimeout(searchTimer);
  const q = searchInput.value.trim();
  if (q.length < 3) { hitList.innerHTML = ''; return; }
  searchTimer = window.setTimeout(async () => {
    try {
      hits = await geocode(q);
      hitList.innerHTML = hits.length
        ? hits.map((h, i) => `<li><button type="button" data-hit="${i}">${esc(h.label)}</button></li>`).join('')
        : `<li class="muted">Aucune adresse en ${esc(territory.name)}</li>`;
    } catch (err) {
      hitList.innerHTML = `<li class="muted">Recherche indisponible (${esc(String((err as Error).message))})</li>`;
    }
  }, 250);
});
hitList.addEventListener('click', (e) => {
  const b = (e.target as HTMLElement).closest<HTMLElement>('[data-hit]');
  if (b) goTo(hits[Number(b.dataset.hit)]);
});
searchForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  const q = searchInput.value.trim();
  if (q.length < 3) return;
  clearTimeout(searchTimer);
  hits = await geocode(q).catch(() => []);
  if (hits[0]) goTo(hits[0]);
});

const st: maplibregl.ExpressionSpecification = ['coalesce', ['feature-state', 's'], S.Fail];
map.on('load', () => {
  map.addSource('cells', { type: 'geojson', data: data as unknown as maplibregl.GeoJSONSourceSpecification['data'], promoteId: 'id' });
  map.addLayer({
    id: 'cells-fill',
    type: 'fill',
    source: 'cells',
    paint: {
      'fill-color': ['match', st, S.Pass, css('--state-pass'), S.Near, css('--state-near'), css('--state-excluded')],
      'fill-opacity': ['match', st, S.Fail, 0, 0.6],
    },
  });
  map.addLayer({
    id: 'cells-outline',
    type: 'line',
    source: 'cells',
    paint: {
      'line-color': css('--state-excluded'),
      'line-width': 1.5,
      'line-opacity': ['case', ['all', ['boolean', ['feature-state', 'o'], false], ['!=', st, S.Fail]], 1, 0],
    },
  });
  map.addSource('pois', { type: 'geojson', data: pois });
  // Built dynamically from meta.json, so the tuple type cannot be checked statically.
  const byCat = (f: (c: Category, i: number) => string, other: string) =>
    ['match', ['get', 'cat'], ...meta.categories.flatMap((c, i) => [c.id, f(c, i)]), other] as unknown as maplibregl.ExpressionSpecification;
  const poiColor = byCat((_, i) => css(poiVar(i)), css('--text-body'));
  map.addLayer({
    id: 'pois',
    type: 'circle',
    source: 'pois',
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, 4, 11, 9, 15, 12],
      'circle-color': poiColor,
      'circle-stroke-color': css('--surface-page'),
      'circle-stroke-width': 2,
    },
  });
  // Letter inside the marker, then the full name at street zoom.
  map.addLayer({
    id: 'pois-short',
    type: 'symbol',
    source: 'pois',
    minzoom: 11,
    layout: { 'text-field': byCat((c) => short(c), ''), 'text-font': ['Noto Sans Bold'], 'text-size': 10, 'text-allow-overlap': true, 'text-ignore-placement': true },
    paint: { 'text-color': css('--surface-page') },
  });
  map.addLayer({
    id: 'pois-label',
    type: 'symbol',
    source: 'pois',
    minzoom: 14,
    layout: { 'text-field': byCat((c) => c.label, ''), 'text-font': ['Noto Sans Regular'], 'text-size': 11, 'text-offset': [0, 1.4], 'text-anchor': 'top' },
    paint: { 'text-color': poiColor, 'text-halo-color': css('--surface-page'), 'text-halo-width': 1.5 },
  });
  applyPois();
  apply();
});

// Only push changed states: keeps a recolour of ~130k cells cheap.
const prev = new Map<string, number>();
let pending = false;
function scheduleApply() {
  if (pending) return;
  pending = true;
  requestAnimationFrame(() => { pending = false; apply(); });
}
function apply() {
  if (!map.getSource('cells')) return;
  const t0 = performance.now();
  let changed = 0;
  const counts = [0, 0, 0, 0];
  for (const f of data.features) {
    const p = f.properties;
    const { s, o } = cellState(p, defs, crit, showExcluded);
    counts[s]++;
    const code = s * 2 + (o ? 1 : 0);
    const id = p.id as string;
    if (prev.get(id) === code) continue;
    prev.set(id, code);
    map.setFeatureState({ source: 'cells', id }, { s, o });
    changed++;
  }
  const t1 = performance.now();
  map.once('idle', () => {
    const t2 = performance.now();
    console.log(`[recolour] ${data.features.length} cells, ${changed} changed: state ${(t1 - t0).toFixed(1)} ms, to idle ${(t2 - t0).toFixed(1)} ms`);
  });
  status.textContent = `${counts[S.Pass]} cellules OK, ${counts[S.Near]} à un critère près, ${counts[S.Excluded]} exclues.`;
}

function applyPois() {
  if (!map.getLayer('pois')) return;
  const filter: maplibregl.FilterSpecification = ['!', ['in', ['get', 'cat'], ['literal', [...poiHidden]]]];
  for (const id of ['pois', 'pois-short', 'pois-label']) map.setFilter(id, filter);
}

// ---------- details ----------
map.on('click', 'pois', (e) => {
  const p = e.features?.[0]?.properties;
  if (!p) return;
  const src = p.src === 'osm' ? 'OpenStreetMap' : 'INSEE BPE';
  const va = (v: unknown) => (v == null ? '' : `, valeur ajoutée ${Number(v) > 0 ? '+' : ''}${v}`);
  const bac = (label: string, rate: unknown, year: unknown, v: unknown) =>
    rate == null ? '' : `<li>${label} : <b>${rate} %</b> (${year}${va(v)})</li>`;
  const results = p.cat === 'lycee'
    ? bac('Bac général et techno', p.bac_gt, p.year_gt, p.va_gt) + bac('Bac pro', p.bac_pro, p.year_pro, p.va_pro) || '<li>Résultats au bac : non publiés</li>'
    : '';
  // School facts (Éducation nationale), present on matched école, collège and lycée POIs.
  const school = p.students == null
    ? (p.school ? '<li>Effectifs : non publiés</li>' : '')
    : `<li>Élèves : <b>${fmt(Number(p.students))}</b>${p.classes == null ? '' : ` en ${fmt(Number(p.classes))} classes`} (rentrée ${p.students_year})</li>`;
  const edu = p.school != null || p.students != null || p.bac_gt != null || p.bac_pro != null;
  new maplibregl.Popup({ maxWidth: '280px' }).setLngLat(e.lngLat).setHTML(`<div class="popup">
    <h3>${esc(catLabel[p.cat] ?? p.cat)}</h3>
    ${p.name || p.school ? `<div>${esc(String(p.name || p.school))}</div>` : ''}
    ${results || school ? `<ul>${school}${results}</ul>` : ''}
    <div class="muted">Source : ${src}${edu ? ', Éducation nationale' : ''}</div></div>`).addTo(map);
  e.originalEvent.stopPropagation();
});
map.on('click', 'cells-fill', (e) => {
  if (map.queryRenderedFeatures(e.point, { layers: ['pois'] }).length) return;
  const f = e.features?.[0];
  if (!f || f.state.s === S.Fail) return;
  const p = f.properties as Cell;
  const lvlTxt = (d: CriterionDef) => (crit[d.key]?.lvl ? ` (bac ≥ ${crit[d.key].lvl} %)` : '');
  const times = timeDefs.map((d) => {
    const v = p[valueKey(d, crit[d.key])];
    return `<li>${esc(d.label)}${lvlTxt(d)} : ${v == null ? 'inaccessible' : fmt(v, 'min')}</li>`;
  }).join('');
  const excl = String(p.excl || '').split(',').filter(Boolean).map((r) => EXCL_LABELS[r] ?? r);
  const fails = failures(p, defs, crit).map(({ def, value, gap }) => {
    const lim = `${def.dir === 'max' ? 'limite' : 'minimum'} ${fmt(crit[def.key].v)}`;
    return value == null
      ? `<li class="fail">${esc(def.label)}${lvlTxt(def)} : inaccessible (${lim})</li>`
      : `<li class="fail">${esc(def.label)}${lvlTxt(def)} : ${fmt(value, def.unit)} (${lim}, ${def.dir === 'max' ? '+' : '−'}${fmt(gap)})</li>`;
  }).join('');
  const html = `<div class="popup">
    <h3>Temps en voiture</h3><ul>${times}</ul>
    <h3>Prix</h3><ul><li>${fmt(p.price, '€/m²')} (${fmt(p.n_sales)} ventes)</li></ul>
    <h3>Quartier (recensement ${p.cy ?? "inconnu"})</h3><ul>
      <li>Chômage : ${fmt(p.unemp, '%')}</li>
      <li>Sans diplôme : ${fmt(p.nodip, '%')}</li>
      <li>Propriétaires : ${fmt(p.owners, '%')}</li></ul>
    ${excl.length ? `<h3>Exclusion</h3><ul>${excl.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}
    ${fails ? `<h3>Critères manqués</h3><ul>${fails}</ul>` : ''}
  </div>`;
  new maplibregl.Popup({ maxWidth: '320px' }).setLngLat(e.lngLat).setHTML(html).addTo(map);
});
map.on('mouseenter', 'cells-fill', () => (map.getCanvas().style.cursor = 'pointer'));
map.on('mouseenter', 'pois', () => (map.getCanvas().style.cursor = 'pointer'));
map.on('mouseleave', 'pois', () => (map.getCanvas().style.cursor = ''));
map.on('mouseleave', 'cells-fill', () => (map.getCanvas().style.cursor = ''));
