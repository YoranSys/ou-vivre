// Pure cell-state logic (spec livability-map, design D10). No DOM, no map.

export type Cell = Record<string, string | number | null>;
export type Category = { id: string; label: string; short?: string; levels?: number[] };

export type CriterionDef = {
  key: string; // cell property: t_<id>, price, unemp, nodip, owners
  label: string;
  unit: string;
  dir: 'max' | 'min';
  min: number;
  max: number;
  step: number;
  def: number;
  defOn: boolean;
  nullFails: boolean; // time null = unreachable = fail; proxies null = unknown = met
  levels?: number[]; // bac success levels: with lvl set, read <key>_bac<lvl> (nearest lycée with success >= lvl %)
};

export type Criterion = { on: boolean; v: number; lvl?: number };

/** Cell property a criterion reads: t_lycee, or t_lycee_bac90 when a bac level is chosen. */
export const valueKey = (d: CriterionDef, c?: Criterion) => (c?.lvl ? `${d.key}_bac${c.lvl}` : d.key);
export type Criteria = Record<string, Criterion>;

export const S = { Pass: 0, Near: 1, Fail: 2, Excluded: 3 } as const;
export type S = (typeof S)[keyof typeof S];

export type Failure = { def: CriterionDef; value: number | null; gap: number | null };

export function buildDefs(categories: Category[]): CriterionDef[] {
  const time = categories.map((c): CriterionDef => ({
    key: `t_${c.id}`, label: c.label, unit: 'min', dir: 'max', min: 5, max: 90, step: 1, def: 30, defOn: true, nullFails: true,
    levels: c.levels?.length ? c.levels : undefined,
  }));
  const proxy = (key: string, label: string, unit: string, dir: 'max' | 'min', min: number, max: number, step: number, def: number): CriterionDef =>
    ({ key, label, unit, dir, min, max, step, def, defOn: false, nullFails: false });
  return [
    ...time,
    proxy('price', 'Prix', '€/m²', 'max', 500, 8000, 100, 3000),
    proxy('unemp', 'Chômage', '%', 'max', 0, 60, 1, 25),
    proxy('nodip', 'Sans diplôme', '%', 'max', 0, 80, 1, 40),
    proxy('owners', 'Propriétaires', '%', 'min', 0, 100, 1, 40),
  ];
}

export const defaultCriteria = (defs: CriterionDef[]): Criteria =>
  Object.fromEntries(defs.map((d) => [d.key, { on: d.defOn, v: d.def }]));

/** Active criteria the cell fails. gap > 0 is the distance to the limit; null when value is null. */
export function failures(cell: Cell, defs: CriterionDef[], crit: Criteria): Failure[] {
  const out: Failure[] = [];
  for (const d of defs) {
    const c = crit[d.key];
    if (!c?.on) continue;
    const value = cell[valueKey(d, c)] as number | null | undefined;
    if (value == null) {
      if (d.nullFails) out.push({ def: d, value: null, gap: null });
      continue;
    }
    const gap = d.dir === 'max' ? value - c.v : c.v - value;
    if (gap > 0) out.push({ def: d, value, gap });
  }
  return out;
}

/** State to draw and whether to draw the grey outline (excluded cell shown with toggle on). */
export function cellState(cell: Cell, defs: CriterionDef[], crit: Criteria, showExcluded: boolean): { s: S; o: boolean } {
  const excluded = !!cell.excl;
  if (excluded && !showExcluded) return { s: S.Excluded, o: false };
  const n = failures(cell, defs, crit).length;
  const s = n === 0 ? S.Pass : n === 1 ? S.Near : S.Fail;
  return { s, o: excluded };
}

// URL: on -> key=value, off -> key=- ; excl=1 when the toggle is on.
export function toQuery(crit: Criteria, showExcluded: boolean): string {
  const p = new URLSearchParams();
  for (const [k, c] of Object.entries(crit)) {
    p.set(k, c.on ? String(c.v) : '-');
    if (c.lvl) p.set(`${k}_bac`, String(c.lvl));
  }
  if (showExcluded) p.set('excl', '1');
  return p.toString();
}

export function fromQuery(q: string, defs: CriterionDef[]): { crit: Criteria; showExcluded: boolean } {
  const p = new URLSearchParams(q);
  const crit = defaultCriteria(defs);
  for (const d of defs) {
    const raw = p.get(d.key);
    if (raw === null) continue;
    if (raw === '-') crit[d.key].on = false;
    else if (Number.isFinite(Number(raw))) crit[d.key] = { on: true, v: Number(raw) };
  }
  for (const d of defs) {
    const lvl = Number(p.get(`${d.key}_bac`));
    if (d.levels?.includes(lvl)) crit[d.key].lvl = lvl;
  }
  return { crit, showExcluded: p.get('excl') === '1' };
}
