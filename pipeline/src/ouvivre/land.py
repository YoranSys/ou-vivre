"""Available area: land (inside communes, outside OSM water) within AVAILABLE_ROAD_M of a road."""
from functools import cache

import geopandas as gpd
import osmium
import shapely
from shapely import wkb

from .config import AREA_CACHE, AVAILABLE_ROAD_M, COMMUNES_URL, DEP, EPSG
from .download import fetch, osm

WATER_TAGS = {("natural", "water"), ("waterway", "riverbank"), ("landuse", "reservoir")}


@cache
def water() -> gpd.GeoSeries:
    """OSM water areas of the area, cached once per OSM extract."""
    cached = AREA_CACHE / f"water_{EPSG}.parquet"
    if cached.exists():
        return gpd.read_parquet(cached).geometry
    fab = osmium.geom.WKBFactory()
    geoms = []
    for o in osmium.FileProcessor(str(osm())).with_areas().with_filter(osmium.filter.EntityFilter(osmium.osm.AREA)):
        if any(o.tags.get(k) == v for k, v in WATER_TAGS):
            try:
                geoms.append(wkb.loads(fab.create_multipolygon(o), hex=True))
            except Exception:
                continue
    out = gpd.GeoSeries(geoms, crs=4326).to_crs(EPSG)
    AREA_CACHE.mkdir(parents=True, exist_ok=True)
    gpd.GeoDataFrame(geometry=out).to_parquet(cached)
    return out


@cache
def land() -> gpd.GeoSeries:
    """Commune polygons of the department."""
    return gpd.read_file(fetch(COMMUNES_URL, f"communes_{DEP}.geojson")).to_crs(EPSG).geometry


def mask(cells: gpd.GeoDataFrame, land_geoms: gpd.GeoSeries, water_geoms: gpd.GeoSeries):
    """True where the cell is available."""
    c = cells.geometry.centroid.values
    land_u = shapely.union_all(land_geoms.values)
    shapely.prepare(land_u)
    on_land = shapely.contains(land_u, c)
    in_water = gpd.GeoDataFrame(geometry=c, crs=cells.crs).sjoin(gpd.GeoDataFrame(geometry=water_geoms), predicate="within", how="left")
    in_water = in_water.groupby(level=0).index_right.count().reindex(range(len(cells)), fill_value=0).values > 0
    return (cells.road_dist_m.values <= AVAILABLE_ROAD_M) & on_land & ~in_water


def available(cells: gpd.GeoDataFrame):
    return mask(cells.reset_index(drop=True), land(), water())
