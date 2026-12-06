import json

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from ouvivre.config import EPSG, SCHEMA
from ouvivre.run import merge, time_keys


def test_merge_matches_schema():
    cells = gpd.GeoDataFrame({"id": ["a", "b"], "road_dist_m": [10, 1500]}, geometry=[box(0, 0, 1, 1), box(1, 1, 2, 2)], crs=EPSG)
    exc = pd.DataFrame({"id": ["a", "b"], "major_road": [True, False], "informal_housing": [True, False]})
    out = merge(cells, {"exclusions": exc})
    assert out.set_index("id").excl.to_dict() == {"a": "major_road,informal_housing", "b": ""}
    fields = json.loads(SCHEMA.read_text())["fields"]
    expected = {k for k in fields if k != "t_<cat>"} | {f"t_{k}" for k in time_keys()}
    assert set(out.columns) - {"geometry"} == expected
