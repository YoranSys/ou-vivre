// Cell data loader: compact OVC1 binary (pipeline/src/ouvivre/export_bin.py), GeoJSON as fallback.
import type { Cell } from './state';

export type CellFeature = { type: 'Feature'; properties: Cell; geometry: { type: 'Polygon'; coordinates: number[][][] } };
export type CellCollection = { type: 'FeatureCollection'; features: CellFeature[] };

type Col = { name: string; type: 'u8' | 'u16' | 'u32'; scale: number; null: number | null };
type Header = {
  v: number; dep: string; epsg: number; utm: { zone: number; south: boolean }; cell: number;
  x0: number; y0: number; n: number; com: string[]; excl: string[]; cols: Col[];
};
const ARRAY = { u8: Uint8Array, u16: Uint16Array, u32: Uint32Array };

/** Gunzip in the browser (and Node >= 18): no dependency. */
export async function gunzip(buf: ArrayBuffer): Promise<ArrayBuffer> {
  return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}

// ---- inverse UTM on GRS80 (Krüger series, Karney 2011): metres -> [lon, lat] degrees ----
const A_ = 6378137, F = 1 / 298.257222101, K0 = 0.9996;
const N = F / (2 - F), N2 = N * N, N3 = N2 * N, N4 = N3 * N;
const RA = (A_ / (1 + N)) * (1 + N2 / 4 + N4 / 64);
const BETA = [N / 2 - (2 * N2) / 3 + (37 * N3) / 96 - N4 / 360, N2 / 48 + N3 / 15 - (437 * N4) / 1440, (17 * N3) / 480 - (37 * N4) / 840, (4397 * N4) / 161280];
const DELTA = [2 * N - (2 * N2) / 3 - 2 * N3 + (116 * N4) / 45, (7 * N2) / 3 - (8 * N3) / 5 - (227 * N4) / 45, (56 * N3) / 15 - (136 * N4) / 35, (4279 * N4) / 630];
const DEG = 180 / Math.PI;

export function utmToLonLat(x: number, y: number, zone: number, south = false): [number, number] {
  const xi = (y - (south ? 10_000_000 : 0)) / (K0 * RA);
  const eta = (x - 500_000) / (K0 * RA);
  let xi1 = xi, eta1 = eta;
  for (let j = 1; j <= 4; j++) {
    xi1 -= BETA[j - 1] * Math.sin(2 * j * xi) * Math.cosh(2 * j * eta);
    eta1 -= BETA[j - 1] * Math.cos(2 * j * xi) * Math.sinh(2 * j * eta);
  }
  const chi = Math.asin(Math.sin(xi1) / Math.cosh(eta1));
  let phi = chi;
  for (let j = 1; j <= 4; j++) phi += DELTA[j - 1] * Math.sin(2 * j * chi);
  const lon0 = zone * 6 - 183;
  return [lon0 + Math.atan2(Math.sinh(eta1), Math.cos(xi1)) * DEG, phi * DEG];
}

/** Decode an (uncompressed) OVC1 buffer into the cell FeatureCollection the map uses. */
export function decodeCells(buf: ArrayBuffer): CellCollection {
  const bytes = new Uint8Array(buf);
  if (new TextDecoder().decode(bytes.subarray(0, 4)) !== 'OVC1') throw new Error('not an OVC1 file');
  const hl = new DataView(buf).getUint32(4, true);
  const h = JSON.parse(new TextDecoder().decode(bytes.subarray(8, 8 + hl))) as Header;
  if (!h.utm) throw new Error(`unsupported projection EPSG:${h.epsg}`);
  let off = 8 + hl;
  const cols = h.cols.map((c) => {
    const T = ARRAY[c.type];
    const a = new T(buf.slice(off, off + h.n * T.BYTES_PER_ELEMENT)); // slice: aligned copy (all browsers are little endian)
    off += h.n * T.BYTES_PER_ELEMENT;
    return { ...c, a };
  });
  const get = (name: string) => cols.find((c) => c.name === name)!.a;
  const I = get('i'), J = get('j');
  const values = cols.filter((c) => c.name !== 'i' && c.name !== 'j');
  // Grid vertices are shared by up to four cells: project each once.
  const vertex = new Map<number, [number, number]>();
  const corner = (i: number, j: number) => {
    const k = i * 65537 + j;
    let p = vertex.get(k);
    if (!p) vertex.set(k, (p = utmToLonLat(h.x0 + i * h.cell, h.y0 + j * h.cell, h.utm.zone, h.utm.south)));
    return p;
  };
  const features: CellFeature[] = new Array(h.n);
  for (let k = 0; k < h.n; k++) {
    const i = I[k], j = J[k];
    const p: Cell = { id: `${h.dep}_${h.x0 + i * h.cell}_${h.y0 + j * h.cell}` };
    for (const c of values) {
      const v = c.a[k];
      if (c.name === 'excl') p.excl = h.excl.filter((_, b) => (v >> b) & 1).join(',');
      else if (c.null !== null && v === c.null) p[c.name] = null;
      else if (c.name === 'com') p.com = h.com[v];
      else p[c.name] = c.scale === 1 ? v : v / c.scale;
    }
    // Same ring order as the GeoJSON export (shapely box): (maxx,miny) (maxx,maxy) (minx,maxy) (minx,miny).
    const a = corner(i + 1, j), ring = [a, corner(i + 1, j + 1), corner(i, j + 1), corner(i, j), a];
    features[k] = { type: 'Feature', properties: p, geometry: { type: 'Polygon', coordinates: [ring] } };
  }
  return { type: 'FeatureCollection', features };
}

/** Load a territory's cells: cells.bin.gz when published, else cells.geojson (debug export, `run.py --geojson`). */
export async function loadCells(dir: string): Promise<CellCollection> {
  const r = await fetch(`${dir}/cells.bin.gz`);
  if (!r.ok) return fetch(`${dir}/cells.geojson`).then((g) => g.json() as Promise<CellCollection>);
  const t0 = performance.now();
  let buf = await r.arrayBuffer();
  const size = buf.byteLength;
  // A server may already have removed the gzip layer (Content-Encoding): check the magic bytes.
  const b = new Uint8Array(buf, 0, 2);
  if (b[0] === 0x1f && b[1] === 0x8b) buf = await gunzip(buf);
  const t1 = performance.now();
  const fc = decodeCells(buf);
  console.log(`[cells] ${fc.features.length} cells, ${(size / 1e3).toFixed(0)} kB -> ${(buf.byteLength / 1e3).toFixed(0)} kB: gunzip ${(t1 - t0).toFixed(1)} ms, decode ${(performance.now() - t1).toFixed(1)} ms`);
  return fc;
}
