// Writes a fixture public/cells.geojson and public/meta.json (schema/cells.json contract).
// The pipeline output overwrites both. Usage: node scripts/fixture.mjs [cellCount]
import { readFileSync, writeFileSync } from 'node:fs';

const n = Number(process.argv[2] ?? 2000);
const side = Math.ceil(Math.sqrt(n));
const cats = [...readFileSync(new URL('../../pipeline/categories.yaml', import.meta.url), 'utf8')
  .matchAll(/- id: (\S+)\s+label: (.+)/g)].map(([, id, label]) => ({ id, label: label.trim() }));

let seed = 42;
const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const maybe = (p, v) => (rnd() < p ? null : v);
const round1 = (v) => Math.round(v * 10) / 10;

const LON0 = -52.33, LAT0 = 4.93, DLAT = 200 / 111320, DLON = DLAT / Math.cos((LAT0 * Math.PI) / 180);
const EXCL = ['major_road', 'informal_housing', 'no_road_access'];
const features = [];
for (let i = 0; i < side; i++) for (let j = 0; j < side; j++) {
  if (features.length >= n) break;
  const lon = LON0 + (i - side / 2) * DLON, lat = LAT0 + (j - side / 2) * DLAT;
  const dist = Math.hypot(i - side / 2, j - side / 2) / (side / 2); // 0 centre .. ~1.4 corner
  const excl = rnd() < 0.08 ? EXCL[Math.floor(rnd() * 3)] : '';
  const props = { id: `973_${350000 + i * 200}_${545000 + j * 200}`, com: '97302' };
  for (const c of cats) props[`t_${c.id}`] = excl === 'no_road_access' ? null : maybe(0.03, Math.round(3 + dist * 30 * (0.5 + rnd()) + (c.id === 'equestre' ? 15 : 0)));
  const nSales = Math.floor(rnd() * 60);
  Object.assign(props, {
    price: nSales < 10 ? null : Math.round(1800 + rnd() * 2500),
    n_sales: nSales,
    unemp: maybe(0.1, round1(8 + rnd() * 30)),
    nodip: maybe(0.1, round1(15 + rnd() * 45)),
    owners: maybe(0.1, round1(20 + rnd() * 60)),
    cy: 2021,
    excl,
  });
  features.push({ type: 'Feature', properties: props, geometry: { type: 'Polygon', coordinates: [[
    [lon, lat], [lon + DLON, lat], [lon + DLON, lat + DLAT], [lon, lat + DLAT], [lon, lat]].map(([x, y]) => [+x.toFixed(6), +y.toFixed(6)])] } });
}
const pub = new URL('../public/', import.meta.url);
writeFileSync(new URL('cells.geojson', pub), JSON.stringify({ type: 'FeatureCollection', features }));
writeFileSync(new URL('meta.json', pub), JSON.stringify({ categories: cats, sources: { fixture: 'Données fictives générées par web/scripts/fixture.mjs' } }, null, 2));
console.log(`wrote ${features.length} cells, ${cats.length} categories`);
