import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { decodeCells, gunzip, utmToLonLat, type CellCollection } from './cells';

// Fixture: 44 real Guyane cells (pipeline/scripts/bin_fixture.py), OVC1 + the GeoJSON export (5 decimals).
const bin = readFileSync(new URL('./fixtures/cells.bin.gz', import.meta.url));
const expected = JSON.parse(readFileSync(new URL('./fixtures/expected.geojson', import.meta.url), 'utf8')) as CellCollection;
const metres = ([lon1, lat1]: number[], [lon2, lat2]: number[]) =>
  Math.hypot((lon1 - lon2) * 111_320 * Math.cos((lat1 * Math.PI) / 180), (lat1 - lat2) * 110_574);

describe('OVC1 decoder', async () => {
  const fc = decodeCells(await gunzip(new Uint8Array(bin).buffer as ArrayBuffer));
  const byId = new Map(fc.features.map((f) => [f.properties.id, f]));

  it('decodes every cell id', () => {
    expect(fc.features.length).toBe(expected.features.length);
    expect([...byId.keys()].sort()).toEqual(expected.features.map((f) => f.properties.id).sort());
  });

  it('gives the same values, unknown values included', () => {
    for (const e of expected.features) expect(byId.get(e.properties.id)!.properties).toEqual(e.properties);
    const nulls = expected.features.filter((f) => f.properties.price === null).length;
    expect(nulls).toBeGreaterThan(0); // the fixture does cover null values
  });

  it('rebuilds each square within 2 m of the GeoJSON corners', () => {
    let worst = 0;
    for (const e of expected.features) {
      const got = byId.get(e.properties.id)!.geometry.coordinates[0];
      e.geometry.coordinates[0].forEach((c, k) => (worst = Math.max(worst, metres(c, got[k]))));
    }
    expect(worst).toBeLessThan(2);
  });

  it('rejects other files', () => {
    expect(() => decodeCells(new TextEncoder().encode('{"type":"FeatureCollection"}').buffer as ArrayBuffer)).toThrow('OVC1');
  });
});

describe('inverse UTM', () => {
  it('maps the zone 22 false easting to the central meridian', () => {
    const [lon, lat] = utmToLonLat(500_000, 0, 22);
    expect(lon).toBeCloseTo(-51, 9);
    expect(lat).toBeCloseTo(0, 9);
  });
});
