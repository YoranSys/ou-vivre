import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from ouvivre import amenities, routing, times


def road(cut_at: float | None = None):
    """Straight two-way road along y = 545100 from x = 352000 to 356000, nodes every 100 m, 60 km/h (6 s per node).
    cut_at: no edge crosses this x (the part beyond is a separate network)."""
    x = np.arange(352000.0, 356001, 100)
    u = np.arange(len(x) - 1)
    keep = np.ones(len(u), bool) if cut_at is None else ~((x[u] < cut_at) & (x[u + 1] > cut_at))
    u = u[keep]
    return routing.build(x, np.full(len(x), 545100.0), np.r_[u, u + 1], np.r_[u + 1, u], np.full(2 * len(u), 60.0), min_component=1)


def cells(n=3):
    # 200 m cells near Cayenne (EPSG 2972); the last one is beyond NO_ROAD_ACCESS_M
    geom = [shapely.box(352000 + 200 * i, 545000, 352200 + 200 * i, 545200) for i in range(n)]
    return gpd.GeoDataFrame({"id": [f"c{i}" for i in range(n)], "road_dist_m": [0, 500, 5000][:n]}, geometry=geom, crs=2972)


def pts(cat, n=2):
    return gpd.GeoDataFrame({"cat": [cat] * n, "src": "bpe"},
                            geometry=[shapely.Point(353000 + 100 * i, 546000) for i in range(n)], crs=2972)


def test_min_ceil_and_unreachable():
    # cell c0 centre x=352100, amenities at x=353000/353100: 900 m at 60 km/h = 54 s -> 1 min
    df = times.compute(cells(), pts("ecole"), ["ecole"], road())
    assert list(df["id"]) == ["c0", "c1", "c2"]
    assert df["t_ecole"].iloc[0] == 1
    assert str(df["t_ecole"].dtype) == "Int32"
    # road cut at x=352450: c1 (centre 352300) and c0 cannot reach the amenities; c2 has no road access
    df = times.compute(cells(), pts("ecole"), ["ecole"], road(cut_at=352450))
    assert df["t_ecole"].isna().tolist() == [True, True, True]


def test_far_amenity_minutes():
    # amenity at x=356000: from c0 (352100) 3.9 km at 60 km/h = 234 s -> 4 min
    far = gpd.GeoDataFrame({"cat": ["hyper"], "src": "bpe"}, geometry=[shapely.Point(356000, 545100)], crs=2972)
    assert times.compute(cells(), far, ["hyper"], road())["t_hyper"].iloc[0] == 4


def test_new_yaml_entry_adds_column(tmp_path):
    y = tmp_path / "cats.yaml"
    y.write_text("- id: pharma\n  label: Pharmacie\n  bpe: [D307]\n  osm: ['amenity=pharmacy']\n")
    cats = amenities.load_categories(y)
    bpe = pd.DataFrame({"typequ": ["D307"], "x": [353000.0], "y": [546000.0]})
    osm = pd.DataFrame({"tag": ["amenity=pharmacy"], "lon": [-52.0], "lat": [5.5]})
    p = amenities.collect(cats, bpe, osm)
    df = times.compute(cells(), p, [c["id"] for c in cats], road())
    assert list(df.columns) == ["id", "t_pharma"]
    assert df["t_pharma"].tolist()[:2] == [1, 1]


def test_osm_bpe_dedupe_300m():
    cats = [{"id": "hyper", "bpe": ["B104"], "osm": ["shop=supermarket"]}]
    bpe = pd.DataFrame({"typequ": ["B104"], "x": [353000.0], "y": [546000.0]})
    near = gpd.GeoSeries([shapely.Point(353250, 546000), shapely.Point(354000, 546000)], crs=2972).to_crs(4326)
    osm = pd.DataFrame({"tag": "shop=supermarket", "lon": near.x, "lat": near.y})
    p = amenities.collect(cats, bpe, osm)
    assert p.groupby("src").size().to_dict() == {"bpe": 1, "osm": 1}  # the 250 m one is dropped, the 1 km one kept
    # another category does not dedupe against hyper BPE points
    cats.append({"id": "epicerie", "bpe": [], "osm": ["shop=supermarket"]})
    assert (amenities.collect(cats, bpe, osm)["cat"] == "epicerie").sum() == 2


def test_bac_level_pseudo_categories(monkeypatch):
    import ouvivre.schools as schools
    from ouvivre.times import with_bac_levels

    pts = gpd.GeoDataFrame({"cat": ["lycee", "lycee", "ecole"], "src": "bpe", "name": None},
                           geometry=[shapely.Point(0, 0), shapely.Point(1000, 0), shapely.Point(5, 5)], crs=2972)
    monkeypatch.setattr(schools, "enrich", lambda p: p.assign(bac_gt=[92.0, 70.0, None], bac_pro=[None, 86.0, None]))
    cats = [{"id": "lycee", "bac_levels": [85, 90]}, {"id": "ecole"}]
    out, ids = with_bac_levels(pts, cats)
    assert ids == ["lycee", "ecole", "lycee_bac85", "lycee_bac90"]
    assert (out.cat == "lycee_bac85").sum() == 2 and (out.cat == "lycee_bac90").sum() == 1
