"""Amenity points per category, from BPE and OSM, as listed in categories.yaml."""
from pathlib import Path

import geopandas as gpd
import numpy as np
import osmium
import pandas as pd
import shapely
import yaml
from pyproj import Transformer

from .config import AREA, CATEGORIES, EPSG, STAGES, T
from .download import fetch, osm

# INSEE BPE 2025 detail file (the INSEE page no longer serves BPE 2024).
# Variable list: LAMBERT_X/LAMBERT_Y are in the CRS given by column EPSG; 2972 for Guyane.
BPE_URL = "https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.parquet"
DEDUP_M = 300  # an OSM point this close to a BPE point of the same category is the same place


def load_categories(path: Path = CATEGORIES) -> list[dict]:
    cats = yaml.safe_load(Path(path).read_text())
    for c in cats:
        c.setdefault("bpe", [])
        c.setdefault("osm", [])
    return cats


def read_bpe(codes: set[str]) -> pd.DataFrame:
    """BPE rows of every area department with a TYPEQU in codes: columns typequ, x, y (territory CRS), name.

    BPE gives each point in the CRS of its column EPSG (2154 on the mainland): reprojected here."""
    if not codes:
        return pd.DataFrame(columns=["typequ", "x", "y", "name"])
    path = fetch(BPE_URL, "bpe25.parquet")
    cols = ["TYPEQU", "LAMBERT_X", "LAMBERT_Y", "EPSG", "NOMRS"]
    df = pd.read_parquet(path, columns=cols, filters=[("DEP", "in", AREA), ("TYPEQU", "in", sorted(codes))])
    df = df.dropna(subset=["LAMBERT_X", "LAMBERT_Y"]).reset_index(drop=True)
    x, y = df["LAMBERT_X"].to_numpy(float, copy=True), df["LAMBERT_Y"].to_numpy(float, copy=True)
    for src in df["EPSG"].astype(str).unique():
        if src != str(EPSG):
            sel = (df["EPSG"].astype(str) == src).to_numpy()
            x[sel], y[sel] = Transformer.from_crs(int(src), EPSG, always_xy=True).transform(x[sel], y[sel])
    return pd.DataFrame({"typequ": df["TYPEQU"], "x": x, "y": y, "name": df["NOMRS"]})


def read_osm(tags: set[str]) -> pd.DataFrame:
    """OSM nodes and way centroids carrying one of tags ("key=value"): columns tag, lon, lat."""
    if not tags:
        return pd.DataFrame(columns=["tag", "lon", "lat", "name"])
    pairs = [tuple(t.split("=", 1)) for t in tags]
    rows = []
    fp = osmium.FileProcessor(str(osm())).with_locations().with_filter(osmium.filter.TagFilter(*pairs))
    for o in fp:
        hit = [f"{k}={v}" for k, v in pairs if o.tags.get(k) == v]
        if o.is_node():
            lon, lat = o.location.lon, o.location.lat
        elif o.is_way():
            pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if not pts:
                continue
            lon, lat = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        else:
            continue
        rows += [(t, lon, lat, o.tags.get("name")) for t in hit]
    return pd.DataFrame(rows, columns=["tag", "lon", "lat", "name"])


def collect(cats: list[dict], bpe: pd.DataFrame, osm_pts: pd.DataFrame) -> gpd.GeoDataFrame:
    """Points per category (columns cat, src, name, geometry; EPSG 2972), OSM deduped against BPE."""
    bpe = bpe.assign(name=bpe.get("name"))
    osm_pts = osm_pts.assign(name=osm_pts.get("name"))
    bpe_g = gpd.GeoDataFrame(bpe, geometry=gpd.points_from_xy(bpe["x"], bpe["y"]), crs=EPSG)
    osm_g = gpd.GeoDataFrame(osm_pts, geometry=gpd.points_from_xy(osm_pts["lon"], osm_pts["lat"]), crs=4326).to_crs(EPSG)
    parts = []
    for c in cats:
        b = bpe_g[bpe_g["typequ"].isin(c["bpe"])]
        o = osm_g[osm_g["tag"].isin(c["osm"])].drop_duplicates(subset="geometry")
        if len(b) and len(o):
            near = shapely.STRtree(b.geometry.values).query(o.geometry.values, predicate="dwithin", distance=DEDUP_M)[0]
            keep = np.ones(len(o), bool)
            keep[near] = False
            o = o[keep]
        for src, g in (("bpe", b), ("osm", o)):
            parts.append(gpd.GeoDataFrame({"cat": [c["id"]] * len(g), "src": src, "name": g["name"].values}, geometry=list(g.geometry.values), crs=EPSG))
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=EPSG)


def run(path: Path = CATEGORIES) -> gpd.GeoDataFrame:
    cats = load_categories(path)
    bpe = read_bpe({code for c in cats for code in c["bpe"]})
    osm_pts = read_osm({t for c in cats for t in c["osm"]})
    pts = collect(cats, bpe, osm_pts)
    if "area_bbox" in T:  # mainland: keep what the OSM extract covers (the department plus its buffer)
        x0, y0, x1, y1 = gpd.GeoSeries(gpd.points_from_xy(T["area_bbox"][::2], T["area_bbox"][1::2]), crs=4326).to_crs(EPSG).total_bounds
        pts = pts.cx[x0:x1, y0:y1].reset_index(drop=True)
    STAGES.mkdir(parents=True, exist_ok=True)
    pts.to_parquet(STAGES / "amenities.parquet")
    return pts


if __name__ == "__main__":
    p = run()
    print(p.groupby(["cat", "src"]).size().unstack(fill_value=0))
