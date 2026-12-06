import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, box

from ouvivre.config import EPSG
from ouvivre.exclusions import from_iris_share, major_road

X0, Y0 = 350000, 550000


def _cell():
    """One 200 m cell; its bottom edge is at Y0."""
    return gpd.GeoDataFrame({"id": ["c"]}, geometry=[box(X0, Y0, X0 + 200, Y0 + 200)], crs=EPSG)


def _road(highway, ref, gap):
    """Horizontal road `gap` metres below the cell edge."""
    line = LineString([(X0 - 1000, Y0 - gap), (X0 + 1000, Y0 - gap)])
    return gpd.GeoDataFrame({"highway": [highway], "ref": [ref]}, geometry=[line], crs=EPSG)


def test_rn1_within_buffer_excluded():
    assert major_road(_cell(), _road("primary", "N 1", 100), 150)[0]


def test_rn1_buffer_changed():
    assert not major_road(_cell(), _road("primary", "N 1", 100), 50)[0]


def test_plain_primary_ignored():
    assert not major_road(_cell(), _road("primary", "", 50), 150)[0]
    assert not major_road(_cell(), _road("primary", "D 5", 50), 150)[0]


def test_corsica_territorial_roads():
    assert major_road(_cell(), _road("primary", "T 20", 100), 150)[0]  # former RN193
    assert major_road(_cell(), _road("secondary", "T 11;E 7", 100), 150)[0]
    assert not major_road(_cell(), _road("secondary", "T 101", 50), 150)[0]  # a branch, not a former RN


def test_trunk_excluded():
    assert major_road(_cell(), _road("trunk", "", 100), 150)[0]


def test_two_reasons():
    cell = _cell()
    assert major_road(cell, _road("trunk", "", 50), 150)[0]
    assert from_iris_share(pd.DataFrame({"fortune_share": [12.0]}), 10)[0]


def test_iris_share():
    df = pd.DataFrame({"fortune_share": [0.01, 0.2, None]})
    assert list(from_iris_share(df, 0.1)) == [False, True, False]
