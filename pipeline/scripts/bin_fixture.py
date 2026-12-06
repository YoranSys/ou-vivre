"""Write the web decoder's test fixture: 50 real Guyane cells as OVC1 (gzip) plus the same cells as GeoJSON.

Run from pipeline/: uv run python scripts/bin_fixture.py  (needs web/public/973/cells.geojson: run.py --geojson)
"""
import gzip
import json

import pandas as pd

from ouvivre import export_bin
from ouvivre.config import ROOT

src = json.loads((ROOT / "web/public/973/cells.geojson").read_text())["features"]
props = pd.DataFrame([f["properties"] for f in src])
# Mix of cases: excluded cells (both reasons), unknown price, unknown census, unreachable times, plain cells.
pick = pd.concat([
    props[props.excl.str.contains(",")].head(5), props[props.excl == "major_road"].head(5),
    props[props.excl == "informal_housing"].head(5), props[props.price.isna()].head(10),
    props[props.unemp.isna()].head(5), props[props.t_hyper.isna()].head(5), props.iloc[::1000].head(15),
]).drop_duplicates("id").head(50)
keep = set(pick.id)
out = ROOT / "web/src/fixtures"
out.mkdir(parents=True, exist_ok=True)
raw = export_bin.encode(pick, dep="973", epsg=2972, utm=22, cell=200, reasons=("major_road", "informal_housing"))
(out / "cells.bin.gz").write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
fc = {"type": "FeatureCollection", "features": [f for f in src if f["properties"]["id"] in keep]}
(out / "expected.geojson").write_text(json.dumps(fc, ensure_ascii=False))
print(len(pick), "cells;", (pick.excl != "").sum(), "excluded;", pick.price.isna().sum(), "null price;", pick.t_hyper.isna().sum(), "null t_hyper")
