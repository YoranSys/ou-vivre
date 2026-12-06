import { describe, expect, it } from 'vitest';
import { buildDefs, cellState, defaultCriteria, failures, fromQuery, S, toQuery, type Cell } from './state';

const defs = buildDefs([
  { id: 'lycee', label: 'Lycée' },
  { id: 'equestre', label: 'Centre équestre' },
]);
const crit = () => {
  const c = defaultCriteria(defs); // times on at 30, proxies off
  c.price = { on: true, v: 3000 };
  return c;
};
const cell = (p: Cell = {}): Cell => ({ t_lycee: 20, t_equestre: 20, price: 2500, unemp: 10, nodip: 20, owners: 50, excl: '', ...p });

describe('cellState', () => {
  it('passes when all active criteria are met', () => {
    expect(cellState(cell(), defs, crit(), false)).toEqual({ s: S.Pass, o: false });
  });

  it('criterion turned off: no failure from equestrian time', () => {
    const c = crit();
    c.t_equestre.on = false;
    expect(cellState(cell({ t_equestre: 80 }), defs, c, false).s).toBe(S.Pass);
  });

  it('near miss: exactly one failed criterion, with gap', () => {
    const f = failures(cell({ t_lycee: 34 }), defs, crit());
    expect(f.map((x) => [x.def.key, x.value, x.gap])).toEqual([['t_lycee', 34, 4]]);
    expect(cellState(cell({ t_lycee: 34 }), defs, crit(), false).s).toBe(S.Near);
  });

  it('fail: two or more failed criteria', () => {
    expect(cellState(cell({ t_lycee: 34, price: 4000 }), defs, crit(), false).s).toBe(S.Fail);
  });

  it('null time fails (unreachable)', () => {
    expect(cellState(cell({ t_lycee: null }), defs, crit(), false).s).toBe(S.Near);
  });

  it('excluded cell meeting all criteria is grey', () => {
    expect(cellState(cell({ excl: 'major_road' }), defs, crit(), false)).toEqual({ s: S.Excluded, o: false });
  });

  it('toggle on: excluded cell meeting all criteria shows pass with outline', () => {
    expect(cellState(cell({ excl: 'major_road' }), defs, crit(), true)).toEqual({ s: S.Pass, o: true });
  });

  it('unknown price counts as met', () => {
    expect(failures(cell({ price: null }), defs, crit())).toEqual([]);
    expect(cellState(cell({ price: null }), defs, crit(), false).s).toBe(S.Pass);
  });

  it('owners is a minimum', () => {
    const c = crit();
    c.owners = { on: true, v: 60 };
    expect(failures(cell({ owners: 50 }), defs, c)[0].gap).toBe(10);
  });
});

describe('URL state', () => {
  it('round-trips criteria and toggle', () => {
    const c = crit();
    c.t_lycee = { on: true, v: 20 };
    c.t_equestre.on = false;
    const back = fromQuery(toQuery(c, true), defs);
    expect(back.showExcluded).toBe(true);
    expect(back.crit.t_lycee).toEqual({ on: true, v: 20 });
    expect(back.crit.t_equestre.on).toBe(false);
    expect(back.crit.price).toEqual({ on: true, v: 3000 });
  });
});

describe('bac level', () => {
  const defs = buildDefs([{ id: 'lycee', label: 'Lycée', levels: [80, 90] }]);
  const cell = { id: 'x', excl: '', t_lycee: 10, t_lycee_bac90: 40, t_lycee_bac80: 20 } as Cell;
  it('reads the time to the nearest lycée at the chosen level', () => {
    const crit = { t_lycee: { on: true, v: 30, lvl: 90 } };
    expect(failures(cell, defs, crit)[0]).toMatchObject({ value: 40, gap: 10 });
    expect(failures(cell, defs, { t_lycee: { on: true, v: 30, lvl: 80 } })).toHaveLength(0);
    expect(failures(cell, defs, { t_lycee: { on: true, v: 30 } })).toHaveLength(0);
  });
  it('round-trips the level in the URL', () => {
    const q = toQuery({ t_lycee: { on: true, v: 25, lvl: 90 } }, false);
    expect(fromQuery(q, defs).crit.t_lycee).toEqual({ on: true, v: 25, lvl: 90 });
  });
});
