"""Area indicators per cell: DVF median EUR/m2 per commune, census IRIS proxy (RP 2022)."""
import subprocess
import zipfile

import geopandas as gpd
import pandas as pd

from . import download, grid
from .config import DEP, DVF_MIN_SALES, EPSG, RAW, STAGES, T

PRICE_M2_MIN, PRICE_M2_MAX = 200, 15000  # EUR/m2 outside this range: data errors, dropped
BUILT = ("Maison", "Appartement")

CENSUS_YEAR = 2022  # latest RP with all three IRIS bases (RP 2023 has no IRIS unemployment)
INSEE = "https://www.insee.fr/fr/statistiques/fichier"
CENSUS = {  # base name -> (insee page id, variables used)
    "activite-residents": ("8647006", ["P22_CHOM1564", "P22_ACT1564"]),
    "diplomes-formation": ("8647010", ["P22_NSCOL15P_DIPLMIN", "P22_NSCOL15P"]),
    "logement": ("8647012", ["P22_RP_PROP", "P22_RP", "P22_RP_HABFOR"]),
}
_IRIS = f"CONTOURS-IRIS_3-0__GPKG_{T['iris']}_2024-01-01"
IRIS_URL = f"https://data.geopf.fr/telechargement/download/CONTOURS-IRIS/{_IRIS}/{_IRIS}.7z"  # IRIS geography 2024 = geography of RP 2022 bases


# --- DVF -------------------------------------------------------------------

def qualifying_sales(dvf: pd.DataFrame) -> pd.DataFrame:
    """One row per qualifying mutation: com, eur_m2."""
    d = dvf[dvf["nature_mutation"] == "Vente"]
    built = d[d["type_local"].isin(BUILT)]
    # geo-dvf repeats a local once per land-culture row: dedupe before counting locals
    locals_ = built.drop_duplicates(["id_mutation", "id_parcelle", "type_local", "surface_reelle_bati"])
    n = locals_.groupby("id_mutation").size()
    single = locals_[locals_["id_mutation"].isin(n[n == 1].index)]
    single = single[single["surface_reelle_bati"] > 0]
    eur_m2 = single["valeur_fonciere"] / single["surface_reelle_bati"]
    out = pd.DataFrame({"com": single["code_commune"].astype(str), "eur_m2": eur_m2})
    return out[out["eur_m2"].between(PRICE_M2_MIN, PRICE_M2_MAX)]


def commune_prices(sales: pd.DataFrame) -> pd.DataFrame:
    """com, price (nullable Int, null below DVF_MIN_SALES), n_sales."""
    g = sales.groupby("com")["eur_m2"].agg(["median", "size"]).reset_index()
    g.columns = ["com", "price", "n_sales"]
    g["price"] = g["price"].round().astype("Int64").where(g["n_sales"] >= DVF_MIN_SALES)
    return g


def load_dvf() -> pd.DataFrame:
    cols = ["id_mutation", "nature_mutation", "valeur_fonciere", "code_commune",
            "id_parcelle", "type_local", "surface_reelle_bati"]
    parts = [pd.read_csv(p, usecols=cols, dtype={"code_commune": str, "id_mutation": str}) for p in download.dvf()]
    if not parts:  # Alsace-Moselle, Mayotte: no DVF, prices stay unknown
        return pd.DataFrame({c: pd.Series(dtype="float" if c in ("valeur_fonciere", "surface_reelle_bati") else "str") for c in cols})
    return pd.concat(parts, ignore_index=True)


# --- Census ----------------------------------------------------------------

def pct(num: pd.Series, den: pd.Series) -> pd.Series:
    """Percentage, null when either side is missing or the denominator is 0."""
    return (100 * num / den.where(den > 0)).round(1)


def census_rates(raw: pd.DataFrame) -> pd.DataFrame:
    """IRIS, unemp, nodip, owners, fortune_share from the raw census variables."""
    return pd.DataFrame({
        "IRIS": raw["IRIS"],
        "unemp": pct(raw["P22_CHOM1564"], raw["P22_ACT1564"]),
        "nodip": pct(raw["P22_NSCOL15P_DIPLMIN"], raw["P22_NSCOL15P"]),
        "owners": pct(raw["P22_RP_PROP"], raw["P22_RP"]),
        "fortune_share": pct(raw["P22_RP_HABFOR"], raw["P22_RP"]),
    })


def read_census_base(name: str, page: str, cols: list[str]) -> pd.DataFrame:
    zpath = download.fetch(f"{INSEE}/{page}/base-ic-{name}-{CENSUS_YEAR}_csv.zip")
    with zipfile.ZipFile(zpath) as z:
        with z.open(f"base-ic-{name}-{CENSUS_YEAR}.CSV") as f:
            df = pd.read_csv(f, sep=";", usecols=["IRIS", "COM", *cols], dtype={"IRIS": str, "COM": str})
    return df[df["COM"].str.startswith(DEP)].drop(columns="COM")


def load_census() -> pd.DataFrame:
    raw = None
    for name, (page, cols) in CENSUS.items():
        df = read_census_base(name, page, cols)
        raw = df if raw is None else raw.merge(df, on="IRIS", how="outer")
    return census_rates(raw)


def load_iris() -> gpd.GeoDataFrame:
    """IGN Contours IRIS of DEP: code_iris, com (communes without IRIS split have one polygon <com>0000)."""
    tag = T["iris"]  # one IGN file per overseas department, one for all of mainland France (LAMB93_FXX)
    gpkg = next(RAW.glob(f"contours_iris_{tag}/**/contours-iris.gpkg"), None)
    if gpkg is None:
        arc = download.fetch(IRIS_URL, f"contours_iris_{tag}_2024.7z")
        out = RAW / f"contours_iris_{tag}"
        out.mkdir(exist_ok=True)
        tar = ["tar", "-xf", str(arc), "-C", str(out), "--include", "*contours-iris.gpkg"]
        subprocess.run(tar, check=True)  # macOS bsdtar reads 7z
        gpkg = next(RAW.glob(f"contours_iris_{tag}/**/contours-iris.gpkg"))
    g = gpd.read_file(gpkg, where=f"code_insee LIKE '{DEP}%'").to_crs(EPSG)
    return g[["code_iris", "code_insee", "geometry"]].rename(columns={"code_insee": "com"})


# --- Join ------------------------------------------------------------------

def assign_iris(cells: gpd.GeoDataFrame, iris: gpd.GeoDataFrame) -> pd.DataFrame:
    """id, code_iris, com by cell centroid; nearest IRIS for centroids just outside (coast, rivers)."""
    pts = gpd.GeoDataFrame({"id": cells["id"].values}, geometry=cells.geometry.centroid.values, crs=cells.crs)
    j = gpd.sjoin_nearest(pts, iris, how="left").drop_duplicates("id")
    return pd.DataFrame(j[["id", "code_iris", "com"]])


def build(cell_iris: pd.DataFrame, prices: pd.DataFrame, census: pd.DataFrame) -> pd.DataFrame:
    df = cell_iris.merge(prices, on="com", how="left")
    df["n_sales"] = df["n_sales"].fillna(0).astype(int)
    df = df.merge(census, left_on="code_iris", right_on="IRIS", how="left")
    has_census = df[["unemp", "nodip", "owners"]].notna().any(axis=1)
    df["cy"] = pd.Series(CENSUS_YEAR, index=df.index, dtype="Int64").where(has_census)
    return df[["id", "com", "price", "n_sales", "unemp", "nodip", "owners", "cy", "fortune_share"]]


def run() -> pd.DataFrame:
    dvf = load_dvf()
    sales = qualifying_sales(dvf)
    n_all = dvf.loc[dvf["nature_mutation"] == "Vente", "id_mutation"].nunique()
    print(f"DVF: {n_all} Vente mutations, {len(sales)} qualifying sales in {PRICE_M2_MIN}-{PRICE_M2_MAX} EUR/m2")
    prices = commune_prices(sales)
    df = build(assign_iris(grid.load(), load_iris()), prices, load_census())
    STAGES.mkdir(parents=True, exist_ok=True)
    df.to_parquet(STAGES / "indicators.parquet", index=False)
    return df


def report(df: pd.DataFrame) -> None:
    priced = df.dropna(subset=["price"]).drop_duplicates("com")
    print(f"cells: {len(df)}; communes with a price: {len(priced)} -> {sorted(priced['com'])}")
    print(f"median of commune medians: {priced['price'].median()} EUR/m2")
    for c in ["com", "price", "unemp", "nodip", "owners", "cy", "fortune_share"]:
        print(f"  {c:14s} non-null: {df[c].notna().mean():.1%}")


if __name__ == "__main__":
    report(run())
