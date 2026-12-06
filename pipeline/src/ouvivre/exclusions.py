"""Exclusion flags per cell: major_road, informal_housing."""
import geopandas as gpd
import numpy as np
import pandas as pd

from . import grid
from .config import INFORMAL_IRIS_SHARE, MAJOR_ROAD_BUFFER_M, MAJOR_ROAD_REF_PATTERN, MAJOR_ROAD_TAGS, STAGES


def near(cells: gpd.GeoDataFrame, shapes: gpd.GeoSeries, buffer_m: float) -> np.ndarray:
    """True for each cell with any part within buffer_m of any shape (STRtree dwithin)."""
    hit = np.zeros(len(cells), dtype=bool)
    if len(shapes):
        idx, _ = gpd.GeoSeries(shapes.values, crs=cells.crs).sindex.query(
            cells.geometry.values, predicate="dwithin", distance=buffer_m
        )
        hit[idx] = True
    return hit


def major_roads(lines: gpd.GeoDataFrame) -> gpd.GeoSeries:
    major = lines.highway.isin(MAJOR_ROAD_TAGS) | lines.ref.fillna("").str.contains(MAJOR_ROAD_REF_PATTERN)
    return lines.geometry[major]


def major_road(cells: gpd.GeoDataFrame, lines: gpd.GeoDataFrame, buffer_m: float = MAJOR_ROAD_BUFFER_M) -> np.ndarray:
    return near(cells, major_roads(lines), buffer_m)


def from_iris_share(cells_with_share: pd.DataFrame, threshold: float) -> np.ndarray:
    """Census fallback: flag cells whose IRIS `fortune_share` exceeds threshold (no buffer)."""
    return (cells_with_share["fortune_share"].fillna(0) > threshold).to_numpy()


def run() -> pd.DataFrame:
    from .roads import roads

    cells = grid.load()
    share = cells[["id"]].merge(pd.read_parquet(STAGES / "indicators.parquet")[["id", "fortune_share"]], on="id", how="left")
    out = pd.DataFrame({
        "id": cells.id,
        "major_road": major_road(cells, roads()),
        "informal_housing": from_iris_share(share, INFORMAL_IRIS_SHARE),
    })
    STAGES.mkdir(parents=True, exist_ok=True)
    out.to_parquet(STAGES / "exclusions.parquet", index=False)
    return out


if __name__ == "__main__":
    out = run()
    print(len(out), "cells")
    for c in ("major_road", "informal_housing"):
        print(f"{c}: {out[c].sum()} ({out[c].mean():.1%})")
    print(f"both: {(out.major_road & out.informal_housing).sum()}")
