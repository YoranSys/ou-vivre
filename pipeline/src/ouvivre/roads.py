"""Road lines from the OSM extract, in the metric CRS, cached once per area (OSM extract)."""
from functools import cache

import geopandas as gpd
import osmium
from shapely import wkb

from .config import AREA_CACHE, DRIVABLE_TAGS, EPSG
from .download import osm


@cache
def roads() -> gpd.GeoDataFrame:
    """All drivable roads of the area: columns highway, ref, geometry (territory CRS)."""
    cached = AREA_CACHE / f"roads_{EPSG}.parquet"
    if cached.exists():
        return gpd.read_parquet(cached)
    fab = osmium.geom.WKBFactory()
    rows = []
    fp = osmium.FileProcessor(str(osm())).with_locations().with_filter(osmium.filter.KeyFilter("highway"))
    for o in fp:
        if o.is_way() and o.tags.get("highway") in DRIVABLE_TAGS and len(o.nodes) > 1:
            try:
                rows.append((o.tags["highway"], o.tags.get("ref", ""), wkb.loads(fab.create_linestring(o), hex=True)))
            except Exception:
                continue
    gdf = gpd.GeoDataFrame(rows, columns=["highway", "ref", "geometry"], crs=4326).to_crs(EPSG)
    AREA_CACHE.mkdir(parents=True, exist_ok=True)
    gdf.to_parquet(cached)
    return gdf
