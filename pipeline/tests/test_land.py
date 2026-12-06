import geopandas as gpd
from shapely.geometry import box

from ouvivre.config import EPSG
from ouvivre.land import mask


def test_mask_road_land_water():
    cells = gpd.GeoDataFrame(
        {"road_dist_m": [100, 600, 100, 100]},
        geometry=[box(0, 0, 200, 200), box(200, 0, 400, 200), box(400, 0, 600, 200), box(2000, 0, 2200, 200)],
        crs=EPSG,
    )
    land = gpd.GeoSeries([box(0, 0, 1000, 1000)], crs=EPSG)
    water = gpd.GeoSeries([box(400, 0, 600, 200)], crs=EPSG)
    assert list(mask(cells, land, water)) == [True, False, False, False]
