"""School facts (Éducation nationale open data) matched to school POIs.

Lycées: bac success rates and student counts. Collèges: student counts. Écoles: pupil and class counts.
"""
import json
import re
import unicodedata
from urllib.parse import quote

import geopandas as gpd
import pandas as pd

from .config import AREA, EPSG, TERRITORIES
from .download import fetch

API = "https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/{ds}/exports/json?where={where}"
MATCH_M = 300  # a BPE point this close to a directory entry is the same school
NAME_MATCH_M = 4000  # BPE points can be several km off (Guadeloupe); a shared name word settles the match
STOP = {
    "LYCEE", "LYCEES", "LPO", "LP", "LGT", "LEGT", "LEGTPA", "METIERS", "GENERAL", "GEN", "TECHNOLOGIQUE", "TECHNOL",
    "PROFESSIONNEL", "POLYVALENT", "SECTION", "ENSEIGNEMENT", "AGRICOLE", "EXTERNAT",
    "COLLEGE", "ECOLE", "ELEMENTAIRE", "PRIMAIRE", "PUBLIQUE", "MATERNELLE", "GROUPE", "SCOLAIRE", "NIVEAU", "APPLICATION",
    "PRIVE", "PRIVEE", "DES", "DE", "DU", "LA", "LE", "LES", "ET", "SAINT", "SAINTE",
}


def _get(ds: str, where: str, name: str) -> pd.DataFrame:
    """One dataset query per area department (format: where and name use {dep}, {dep3} = 3-digit code, {edu})."""
    parts = []
    for dep in AREA:
        kw = {"dep": dep, "dep3": dep.zfill(3), "edu": TERRITORIES[dep]["edu"]}
        q = where.format(**kw)
        parts.append(pd.DataFrame(json.loads(fetch(API.format(ds=ds, where=quote(q)), name.format(**kw)).read_text())))
    return pd.concat(parts, ignore_index=True)


def _latest(df: pd.DataFrame, key: str, year_col: str) -> pd.DataFrame:
    df = df.assign(year=df[year_col].astype(str).str[:4].astype(int))
    return df[df.year == df.groupby(key).year.transform("max")]


def directory(type_etablissement: str, extra: str = "") -> gpd.GeoDataFrame:
    """Directory entries of the area (annuaire de l'éducation): uai, school (official name), geometry."""
    where = 'code_departement="{dep3}" and type_etablissement="%s"%s' % (type_etablissement, extra)
    d = _get("fr-en-annuaire-education", where, f"annuaire_{type_etablissement}{extra}".translate(str.maketrans("éè =", "ee__")) + "_{dep}.json")
    d = d.dropna(subset=["latitude", "longitude"])
    return gpd.GeoDataFrame(
        {"uai": d.identifiant_de_l_etablissement, "school": d.nom_etablissement},
        geometry=gpd.points_from_xy(d.longitude, d.latitude), crs=4326,
    ).to_crs(EPSG)


def lycee_facts() -> pd.DataFrame:
    """Per UAI: latest bac rates (bac_gt, bac_pro, value added, year) and students (GT + vocational, rentrée)."""
    gt = _latest(_get("fr-en-indicateurs-de-resultat-des-lycees-gt_v2", 'code_departement="{dep}"', "bac_gt_{dep}.json"), "uai", "annee")
    gt = gt.groupby("uai").last()
    gt = pd.DataFrame({"bac_gt": gt.taux_reu_total, "va_gt": pd.to_numeric(gt.va_reu_total), "year_gt": gt.year})
    pro = _get("fr-en-indicateurs-de-resultat-des-lycees-denseignement-professionnels", 'departement="{edu}"', "bac_pro_{dep}.json")
    pro = _latest(pro, "code_etablissement", "annee").groupby("code_etablissement").last()
    pro = pd.DataFrame({"bac_pro": pro.taux_brut_de_reussite_total_secteurs, "va_pro": pd.to_numeric(pro.va_reu_total), "year_pro": pro.year})
    sgt = _latest(_get("fr-en-lycee_gt-effectifs-niveau-sexe-lv", 'code_departement_pays="{dep}"', "eleves_lgt_{dep}.json"), "numero_lycee", "rentree_scolaire")
    sgt = sgt.groupby("numero_lycee").agg(n=("nombre_d_eleves", "sum"), y=("year", "max"))
    spro = _latest(_get("fr-en-lycee_pro-effectifs-niveau-sexe-mef", 'code_departement="{dep}"', "eleves_lp_{dep}.json"), "numero_d_etablissement", "rentree_scolaire")
    spro = spro.groupby("numero_d_etablissement").agg(n=("nombre_d_eleves_total", "sum"), y=("year", "max"))
    students = pd.concat([sgt, spro]).groupby(level=0).agg(students=("n", "sum"), students_year=("y", "max"))
    return gt.join(pro, how="outer").join(students, how="outer").rename_axis("uai").reset_index()


def ecole_facts() -> pd.DataFrame:
    """Per UAI: pupils and classes at the latest rentrée."""
    e = _latest(_get("fr-en-ecoles-effectifs-nb_classes", 'code_departement="{dep}"', "eleves_ecoles_{dep}.json"), "numero_ecole", "rentree_scolaire")
    e = e.groupby("numero_ecole").last()
    return pd.DataFrame({"students": e.nombre_total_eleves, "classes": e.nombre_total_classes, "students_year": e.year}).rename_axis("uai").reset_index()


def college_facts() -> pd.DataFrame:
    """Per UAI: students (incl. SEGPA and ULIS) at the latest rentrée."""
    c = _latest(_get("fr-en-college-effectifs-niveau-sexe-lv", 'code_dept="{dep}"', "eleves_colleges_{dep}.json"), "numero_college", "rentree_scolaire")
    c = c.groupby("numero_college").last()
    n = c[["nombre_d_eleves_total_hors_segpa_hors_ulis", "nombre_d_eleves_total_segpa", "nombre_d_eleves_total_ulis"]].sum(axis=1, min_count=1)
    return pd.DataFrame({"students": n, "students_year": c.year}).rename_axis("uai").reset_index()


# POI category -> directory type (+ filter) and facts loader
KINDS = {
    "lycee": (("Lycée", ""), lycee_facts),
    "college": (("Collège", ""), college_facts),
    "ecole": (("Ecole", " and ecole_elementaire=1"), ecole_facts),
    "maternelle": (("Ecole", " and ecole_maternelle=1"), ecole_facts),
}


def _words(name) -> set[str]:
    """Significant upper-case words of a school name, accents and punctuation removed."""
    if not isinstance(name, str):
        return set()
    flat = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper()
    return {w for w in re.split(r"[^A-Z0-9]+", flat) if len(w) > 2 and w not in STOP}


def match(pois: gpd.GeoDataFrame, cat: str, schools: gpd.GeoDataFrame, facts: pd.DataFrame) -> pd.DataFrame:
    """Facts for the POIs of `cat`, indexed like pois.

    A directory entry belongs to a POI when it lies within MATCH_M, or within NAME_MATCH_M and shares a
    significant name word. A lycée and its vocational section often share one site with separate UAIs:
    their facts are combined (first non-null value, entries with facts first; students summed).
    """
    sel = pois[pois.cat == cat][["name", "geometry"]]
    j = gpd.sjoin(sel, schools.assign(geometry=schools.buffer(NAME_MATCH_M)), predicate="within")
    j["d"] = [g.distance(schools.geometry.loc[i]) for g, i in zip(j.geometry, j.index_right)]
    j["shared"] = [len(_words(a) & _words(b)) for a, b in zip(j.name, j.school)]
    j = j[(j.d <= MATCH_M) | (j.shared > 0)]
    j = j.drop(columns=["geometry", "index_right", "name"]).merge(facts, on="uai", how="left").set_index(j.index)
    cols = [c for c in facts.columns if c != "uai"]
    j["has"] = j[cols].notna().any(axis=1)
    j = j.sort_values(["has", "shared", "d"], ascending=[False, False, True])
    out = j.groupby(level=0).first()  # first non-null per column
    if "students" in j:
        # Sum students over the entries of the same site: the best-named group, or those within MATCH_M.
        best = j.groupby(level=0).shared.transform("max")
        site = j[(j.shared == best) & ((j.shared > 0) | (j.d <= MATCH_M))].drop_duplicates(subset="uai")
        out["students"] = site.groupby(level=0).students.sum(min_count=1)
    return out.drop(columns=["uai", "has", "d", "shared"])


def enrich(pois: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add school facts (school, students, students_year, classes, bac_*) to the school POIs of KINDS."""
    parts = []
    for cat, ((typ, extra), facts) in KINDS.items():
        if (pois.cat == cat).any():
            parts.append(match(pois, cat, directory(typ, extra), facts()))
    return pois.join(pd.concat(parts)) if parts else pois
