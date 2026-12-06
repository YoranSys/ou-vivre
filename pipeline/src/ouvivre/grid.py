"""200 m grid: cells whose centre lies within NO_ROAD_ACCESS_M of a drivable road, with that distance."""
import geopandas as gpd
import numpy as np
import shapely

from .config import CELL_M, DEP, EPSG, NO_ROAD_ACCESS_M, STAGES
from .roads import roads


def make_grid(lines: gpd.GeoSeries, extent: tuple[float, float, float, float] | None = None) -> gpd.GeoDataFrame:
    """Cells over extent (default: the lines' bounds plus NO_ROAD_ACCESS_M) near a road; ids from the lower-left corner."""
    if extent is None:
        x0, y0, x1, y1 = lines.total_bounds
        extent = (x0 - NO_ROAD_ACCESS_M, y0 - NO_ROAD_ACCESS_M, x1 + NO_ROAD_ACCESS_M, y1 + NO_ROAD_ACCESS_M)
    x0, y0, x1, y1 = extent
    x0, y0 = np.floor(x0 / CELL_M) * CELL_M, np.floor(y0 / CELL_M) * CELL_M
    gx, gy = np.meshgrid(np.arange(x0, x1, CELL_M), np.arange(y0, y1, CELL_M))
    gx, gy = gx.ravel().astype(int), gy.ravel().astype(int)
    centres = shapely.points(gx + CELL_M / 2, gy + CELL_M / 2)
    tree = shapely.STRtree(lines.values)
    # + 0.5: road_dist_m is rounded to the metre, and the available-area rule compares it with <= NO_ROAD_ACCESS_M
    (cell, _), dist = tree.query_nearest(centres, max_distance=NO_ROAD_ACCESS_M + 0.5, return_distance=True, all_matches=False)
    gx, gy = gx[cell], gy[cell]
    ids = [f"{DEP}_{x}_{y}" for x, y in zip(gx, gy)]
    cells = gpd.GeoDataFrame({"id": ids}, geometry=shapely.box(gx, gy, gx + CELL_M, gy + CELL_M), crs=EPSG)
    cells["road_dist_m"] = dist.round().astype(int)
    return cells


def run() -> gpd.GeoDataFrame:
    from .land import land  # department extent; roads come from the whole area

    cells = make_grid(roads().geometry, tuple(land().total_bounds))
    STAGES.mkdir(parents=True, exist_ok=True)
    cells.to_parquet(STAGES / "grid.parquet")
    return cells


def load() -> gpd.GeoDataFrame:
    return gpd.read_parquet(STAGES / "grid.parquet")


if __name__ == "__main__":
    c = run()
    print(len(c), "cells")
