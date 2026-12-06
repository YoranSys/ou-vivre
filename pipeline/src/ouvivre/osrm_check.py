"""Optional accuracy check: OSRM /table times on a random sample of cells against stages/times.parquet.

Needs the territory's OSRM container (pipeline/osrm/run.sh <dep>). Run: OUVIVRE_DEP=971 python -m ouvivre.osrm_check [n]
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

from . import grid
from .config import OSRM_URL, STAGES

OSRM = os.environ.get("OSRM_URL", OSRM_URL)
BATCH = 500  # sources per request: keeps the GET URL around 20 kB
WORKERS = 4


def _fmt(lonlat: np.ndarray) -> str:
    return ";".join(f"{x:.5f},{y:.5f}" for x, y in lonlat)


def nearest_minutes(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Per source row (lon, lat): min drive seconds to any dst, ceiled to minutes; NaN when none is reachable."""
    out = np.full(len(src), np.nan)
    if not len(dst):
        return out
    dst_part = _fmt(dst)

    def one(i: int) -> None:
        s = src[i : i + BATCH]
        n, m = len(s), len(dst)
        url = (f"{OSRM}/table/v1/driving/{_fmt(s)};{dst_part}"
               f"?sources={';'.join(map(str, range(n)))}"
               f"&destinations={';'.join(map(str, range(n, n + m)))}&annotations=duration")
        r = requests.get(url, timeout=300)
        r.raise_for_status()
        d = np.array(r.json()["durations"], dtype=float)  # None (unreachable) -> nan
        best = np.where(np.isnan(d), np.inf, d).min(axis=1)
        out[i : i + n] = np.where(np.isinf(best), np.nan, np.ceil(best / 60))

    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(one, range(0, len(src), BATCH)))
    return out


def compare(n: int = 2000) -> pd.DataFrame:
    """Per category: mean error, bias and share within 2 min, OSRM taken as reference."""
    cells = grid.load().sample(min(n, len(grid.load())), random_state=0)
    ours = pd.read_parquet(STAGES / "times.parquet").set_index("id").loc[cells["id"]]
    pts = gpd.read_parquet(STAGES / "amenities.parquet")
    src = cells.geometry.centroid.to_crs(4326).get_coordinates().to_numpy()
    rows = []
    for cat in sorted(pts["cat"].unique()):
        ref = nearest_minutes(src, pts[pts["cat"] == cat].geometry.to_crs(4326).get_coordinates().to_numpy())
        est = ours[f"t_{cat}"].astype(float).to_numpy()
        ok = ~np.isnan(ref) & ~np.isnan(est)
        err = est[ok] - ref[ok]
        rows.append({"cat": cat, "cells": int(ok.sum()), "mae_min": round(np.abs(err).mean(), 2),
                     "bias_min": round(err.mean(), 2), "within_2min": round((np.abs(err) <= 2).mean(), 3)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print(compare(int(sys.argv[1]) if len(sys.argv) > 1 else 2000).to_string(index=False))
