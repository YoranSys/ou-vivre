"""Merge stage outputs into web/public/cells.geojson + meta.json (orchestrator step)."""
import json
import sys

import geopandas as gpd
import shapely
import pandas as pd
import yaml

from . import export_bin, grid
from .config import CATEGORIES, CELL_M, DEP, EPSG, SITE_URL, STAGES, TERRITORIES, WEB_PUBLIC, WEB_ROOT, T
from .land import available

STAGE_FILES = ("times", "indicators", "exclusions")
REASONS = ("major_road", "informal_housing")


def categories() -> list[dict]:
    return yaml.safe_load(CATEGORIES.read_text())


def time_keys() -> list[str]:
    """Category ids plus their bac-level variants (<id>_bac<N>)."""
    return [k for c in categories() for k in [c["id"], *(f"{c['id']}_bac{n}" for n in c.get("bac_levels", []))]]


def merge(cells: gpd.GeoDataFrame, stages: dict[str, pd.DataFrame]) -> gpd.GeoDataFrame:
    out = cells[["id", "road_dist_m", "geometry"]]
    for df in stages.values():
        out = out.merge(df, on="id", how="left")
    reasons = [out.get(r, pd.Series(False, index=out.index)).fillna(False).astype(bool).map({True: r, False: ""}) for r in REASONS]
    out["excl"] = pd.concat(reasons, axis=1).apply(lambda r: ",".join(x for x in r if x), axis=1)
    keep = ["id", "com", *[f"t_{k}" for k in time_keys()], "price", "n_sales", "unemp", "nodip", "owners", "cy", "excl"]
    for k in keep:
        if k not in out:
            out[k] = None
    for k in ("unemp", "nodip", "owners"):
        out[k] = out[k].astype(float).round(1)
    return gpd.GeoDataFrame(out[keep], geometry=out.geometry, crs=cells.crs)


def write_territories() -> None:
    """Index of the territories that have data, read by the web app's territory selector."""
    built = [{"dep": d, "name": t["name"], "region": t["region"], "center": t["center"], "zoom": t["zoom"]}
             for d, t in TERRITORIES.items() if (WEB_ROOT / d / "cells.bin.gz").exists()]
    (WEB_ROOT / "territories.json").write_text(json.dumps(built, ensure_ascii=False, indent=1))
    urls = [SITE_URL] + [f"{SITE_URL}?dep={t['dep']}" for t in built]
    (WEB_ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")


POI_MARGIN_M = 10_000  # mainland markers: the department plus this margin (drive times use the whole 40 km area)
UNNAMED_CATS = {"medecin"}  # categories whose names are people


def export_pois() -> None:
    """pois.geojson: amenity markers with school facts, empty fields left out."""
    from .land import land
    from .schools import enrich

    pts = gpd.read_parquet(STAGES / "amenities.parquet")[["cat", "src", "name", "geometry"]]
    if "area_bbox" in T:
        zone = shapely.union_all(land().simplify(100).values).buffer(POI_MARGIN_M, resolution=4)
        pts = pts[shapely.within(pts.geometry.values, zone)]
    pois = enrich(pts.reset_index(drop=True)).to_crs(4326)
    pois.loc[pois["cat"].isin(UNNAMED_CATS), "name"] = None  # doctors' names are personal data: not published

    def clean(v):
        if isinstance(v, float) and v.is_integer():
            return int(v)
        return v.item() if hasattr(v, "item") else v

    props = pois.drop(columns="geometry").to_dict("records")
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(g.x, 5), round(g.y, 5)]},
              "properties": {k: clean(v) for k, v in p.items() if not pd.isna(v)}}
             for g, p in zip(pois.geometry, props)]
    (WEB_PUBLIC / "pois.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats},
                                                        ensure_ascii=False, separators=(",", ":")))


def export(gdf: gpd.GeoDataFrame, geojson: bool = False) -> None:
    """Write the web files. Cells go to the compact binary cells.bin.gz; cells.geojson only when asked (debugging)."""
    WEB_PUBLIC.mkdir(parents=True, exist_ok=True)
    export_bin.write(pd.DataFrame(gdf.drop(columns="geometry")), WEB_PUBLIC / "cells.bin.gz",
                     dep=DEP, epsg=EPSG, utm=T["utm"], south=T.get("south", False), cell=CELL_M, reasons=REASONS)
    geo = WEB_PUBLIC / "cells.geojson"
    if geojson:
        gdf.to_crs(4326).to_file(geo, driver="GeoJSON", COORDINATE_PRECISION=5, WRITE_NAME=False)
    else:
        geo.unlink(missing_ok=True)  # a stale GeoJSON would shadow nothing, but would be published
    export_pois()
    meta = {
        "categories": [{"id": c["id"], "label": c["label"], "short": c.get("short") or c["label"][0], "levels": c.get("bac_levels", [])}
                       for c in categories()],
        "sources": {
            "routes": f"OpenStreetMap contributors (Geofabrik {T['name']}), OSRM",
            "equipements": "INSEE BPE 2025",
            "bac": "Éducation nationale, indicateurs de résultat des lycées (GT 2025, pro dernière année publiée)",
            "prix": "DVF (DGFiP, geo-dvf Etalab) 2021-2025",
            "quartier": "INSEE recensement, IRIS",
            "habitat_spontane": "INSEE RP 2022, IRIS: habitations de fortune > 10 % des résidences principales",
        },
    }
    (WEB_PUBLIC / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    write_territories()


def main() -> None:
    if "--all" in sys.argv:  # full rebuild; needs the OSRM container (pipeline/osrm/run.sh)
        from . import exclusions, indicators, times

        grid.run()
        for stage in (times, indicators, exclusions):
            stage.run()
    stages = {}
    for name in STAGE_FILES:
        p = STAGES / f"{name}.parquet"
        if p.exists():
            stages[name] = pd.read_parquet(p).drop(columns=["fortune_share"], errors="ignore")
        else:
            print(f"warning: missing stage {name}", file=sys.stderr)
    cells = grid.load()
    cells = cells[available(cells)]
    gdf = merge(cells, stages)
    export(gdf, geojson="--geojson" in sys.argv)
    size = (WEB_PUBLIC / "cells.bin.gz").stat().st_size / 1e3
    print(f"{len(gdf)} cells, cells.bin.gz {size:.0f} KB, excluded {(gdf.excl != '').mean():.0%}")


if __name__ == "__main__":
    main()
