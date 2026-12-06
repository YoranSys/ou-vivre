import gzip
import json

import numpy as np
import pandas as pd
import pytest

from ouvivre import export_bin
from ouvivre.config import ROOT

KW = dict(dep="973", epsg=2972, utm=22, cell=200, reasons=("major_road", "informal_housing"))


def cells() -> pd.DataFrame:
    return pd.DataFrame({
        "id": ["973_351000_348800", "973_351200_348800", "973_351000_349000"],
        "com": ["97356", None, "97302"],
        "t_ecole": pd.array([0, None, 254], dtype="Int32"),
        "t_far": pd.array([300, 12, None], dtype="Int32"),
        "price": pd.array([None, 2100, 1800], dtype="Int64"),
        "n_sales": [0, 54, 12],
        "unemp": [10.8, None, 33.3],
        "cy": pd.array([2022, None, 2022], dtype="Int64"),
        "excl": ["", "major_road,informal_housing", "informal_housing"],
    })


def same(a: pd.DataFrame, b: pd.DataFrame) -> None:
    assert list(a["id"]) == list(b["id"])
    for c in a.columns.drop("id"):
        x, y = a[c].reset_index(drop=True), b[c]
        if c in ("com", "excl"):
            assert list(x.fillna("")) == list(y.fillna("")), c
        else:
            x = pd.to_numeric(x, errors="coerce").astype(float)
            assert (x.isna().values == y.isna().values).all(), f"{c} nulls"
            assert np.allclose(x.fillna(-1), y.fillna(-1)), c


def test_round_trip_with_nulls():
    df = cells()
    back = export_bin.decode(export_bin.encode(df, **KW))
    same(df, back)


def test_types_fit_values_and_keep_null_free():
    raw = export_bin.encode(cells(), **KW)
    h = json.loads(raw[8 : 8 + int.from_bytes(raw[4:8], "little")])
    types = {c["name"]: c["type"] for c in h["cols"]}
    assert types["t_ecole"] == "u8"  # 254 fits, 255 = null
    assert types["t_far"] == "u16"  # 300 does not fit in u8
    assert types["unemp"] == "u16"  # 33.3 % stored as 333


@pytest.mark.parametrize("dep", ["973", "971"])
def test_matches_geojson_export(dep):
    """Decoded binary = GeoJSON export, field for field (needs `python -m ouvivre.run --geojson`)."""
    d = ROOT / "web" / "public" / dep
    if not ((d / "cells.geojson").exists() and (d / "cells.bin.gz").exists()):
        pytest.skip("run the export with --geojson first")
    geo = pd.DataFrame([f["properties"] for f in json.loads((d / "cells.geojson").read_text())["features"]])
    same(geo, export_bin.decode(gzip.decompress((d / "cells.bin.gz").read_bytes())))
