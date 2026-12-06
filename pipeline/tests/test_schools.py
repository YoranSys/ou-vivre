import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from ouvivre.config import EPSG
from ouvivre.schools import match


def _pois(names, pts, cat="lycee"):
    return gpd.GeoDataFrame({"cat": cat, "src": "bpe", "name": names}, geometry=[Point(*p) for p in pts], crs=EPSG)


def _schools(rows):
    return gpd.GeoDataFrame({"uai": [r[0] for r in rows], "school": [r[1] for r in rows]},
                            geometry=[Point(*r[2]) for r in rows], crs=EPSG)


def test_nearest_within_300m_and_too_far():
    pois = _pois([None, None], [(0, 0), (5000, 0)])
    facts = pd.DataFrame({"uai": ["A"], "bac_gt": [91.0], "students": [800]})
    out = match(pois, "lycee", _schools([("A", "Lycée A", (100, 0))]), facts)
    assert out.loc[0, "bac_gt"] == 91.0 and out.loc[0, "school"] == "Lycée A"
    assert 1 not in out.index


def test_name_match_beyond_300m():
    pois = _pois(["LPO LYCEE DES METIERS ELIE CASTOR"], [(0, 0)])
    schools = _schools([("A", "Lycée polyvalent Élie Castor", (2000, 0)), ("B", "Lycée Félix Éboué", (1500, 0))])
    facts = pd.DataFrame({"uai": ["A", "B"], "bac_gt": [93.0, 88.0], "students": [900, 700]})
    out = match(pois, "lycee", schools, facts)
    assert out.loc[0, "bac_gt"] == 93.0 and out.loc[0, "students"] == 900


def test_same_site_combined_and_students_summed():
    pois = _pois(["LYCEE POLYVALENT X"], [(0, 0)])
    schools = _schools([("SEP", "Section d'enseignement professionnel X", (5, 0)), ("LPO", "Lycée polyvalent X", (10, 0))])
    facts = pd.DataFrame({"uai": ["LPO", "SEP"], "bac_gt": [90.0, None], "bac_pro": [None, 70.0], "students": [600, 250]})
    out = match(pois, "lycee", schools, facts)
    assert out.loc[0, "bac_gt"] == 90.0 and out.loc[0, "bac_pro"] == 70.0
    assert out.loc[0, "students"] == 850


def test_ecole_pupils():
    pois = _pois(["ECOLE ELEMENTAIRE PUBLIQUE JEAN MACE"], [(0, 0)], cat="ecole")
    schools = _schools([("E1", "Ecole élémentaire Jean Macé", (900, 0)), ("E2", "Ecole élémentaire Victor Hugo", (200, 0))])
    facts = pd.DataFrame({"uai": ["E1", "E2"], "students": [210, 150], "classes": [9, 6]})
    out = match(pois, "ecole", schools, facts)
    assert out.loc[0, "students"] == 210 and out.loc[0, "classes"] == 9  # name wins over nearer school
