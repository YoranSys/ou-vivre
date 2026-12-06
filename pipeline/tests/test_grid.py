import geopandas as gpd
from shapely.geometry import LineString

from ouvivre.config import EPSG, NO_ROAD_ACCESS_M
from ouvivre.grid import make_grid


def _line():
    return gpd.GeoSeries([LineString([(350000, 550000), (360000, 550000)])], crs=EPSG)


def test_ids_stable():
    a, b = make_grid(_line()), make_grid(_line())
    assert list(a.id) == list(b.id)
    assert a.id.iloc[0].startswith("973_")


def test_only_cells_near_a_road():
    cells = make_grid(_line())
    assert (cells.road_dist_m <= NO_ROAD_ACCESS_M).all()
    assert cells.road_dist_m.max() > NO_ROAD_ACCESS_M - 200
    # 6 rows of 50 cells along the line (centres 100, 300, 500 m away on each side), plus 8 cells past each end
    # (centre within 500 m of the end point: dx 100 or 300, dy 100 or 300)
    assert len(cells) == 6 * 50 + 2 * 8


def test_extent_limits_cells():
    cells = make_grid(_line(), (350000, 549000, 352000, 551000))
    assert cells.geometry.bounds.minx.min() >= 350000 and cells.geometry.bounds.maxx.max() <= 352000
