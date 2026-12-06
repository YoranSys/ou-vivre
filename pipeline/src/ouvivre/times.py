"""Car drive minutes from each cell centre to the nearest amenity of each category (in-process road graph, routing.py)."""
import time

import geopandas as gpd
import numpy as np
import pandas as pd

from . import amenities, grid, routing
from .config import CATEGORIES, NO_ROAD_ACCESS_M, STAGES


def compute(cells: gpd.GeoDataFrame, pts: gpd.GeoDataFrame, cat_ids: list[str], g: routing.Graph) -> pd.DataFrame:
    ok = (cells["road_dist_m"] <= NO_ROAD_ACCESS_M).values
    c = cells[ok].geometry.centroid
    cell_nodes = routing.snap(g, np.c_[c.x, c.y])
    out = pd.DataFrame({"id": cells["id"].values})
    for cid in cat_ids:
        p = pts[pts["cat"] == cid].geometry
        col = pd.array([pd.NA] * len(cells), dtype="Int32")
        col[ok] = pd.array(routing.nearest_minutes(g, cell_nodes, np.c_[p.x, p.y]), dtype="Float64").astype("Int32")
        out[f"t_{cid}"] = col
    return out


def with_bac_levels(pts: gpd.GeoDataFrame, cats: list[dict]) -> tuple[gpd.GeoDataFrame, list[str]]:
    """Add pseudo categories <id>_bac<N>: points of <id> whose best bac success rate is >= N %."""
    ids = [c["id"] for c in cats]
    leveled = [c for c in cats if c.get("bac_levels")]
    if not leveled:
        return pts, ids
    from .schools import enrich

    rich = enrich(pts)
    rate = rich[["bac_gt", "bac_pro"]].max(axis=1)
    extra = []
    for c in leveled:
        for n in c["bac_levels"]:
            sel = rich[(rich.cat == c["id"]) & (rate >= n)][["cat", "src", "geometry"]].assign(cat=f"{c['id']}_bac{n}")
            extra.append(sel)
            ids.append(f"{c['id']}_bac{n}")
    return gpd.GeoDataFrame(pd.concat([pts[["cat", "src", "geometry"]], *extra], ignore_index=True), crs=pts.crs), ids


def run() -> pd.DataFrame:
    cats = amenities.load_categories(CATEGORIES)
    pts = amenities.run(CATEGORIES)
    pts, cat_ids = with_bac_levels(pts, cats)
    cells = grid.load()
    t0 = time.time()
    g = routing.graph()
    print(f"road graph {time.time() - t0:.0f} s")
    df = compute(cells, pts, cat_ids, g)
    STAGES.mkdir(parents=True, exist_ok=True)
    df.to_parquet(STAGES / "times.parquet", index=False)
    print(f"routing {time.time() - t0:.0f} s")
    print(pts.groupby(["cat", "src"]).size().unstack(fill_value=0))
    print(f"{len(df)} cells; non-null share:")
    print(df.drop(columns="id").notna().mean().round(3).to_string())
    return df


if __name__ == "__main__":
    run()
