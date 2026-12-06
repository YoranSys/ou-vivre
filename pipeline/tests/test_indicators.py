import pandas as pd

from ouvivre.indicators import build, census_rates, commune_prices, qualifying_sales


def row(mut, com="97302", typ="Appartement", surf=50, val=100000, parcel="P1", nature="Vente"):
    return {"id_mutation": mut, "nature_mutation": nature, "valeur_fonciere": val, "code_commune": com,
            "id_parcelle": parcel, "type_local": typ, "surface_reelle_bati": surf}


def test_multi_local_mutation_excluded():
    dvf = pd.DataFrame([
        row("m1"),
        row("m2"), row("m2", surf=60),  # two apartments in one mutation
        row("m3"), row("m3", typ="Dépendance", surf=None),  # apartment + garage: kept
        row("m4", typ="Maison"), row("m4", typ="Maison"),  # same house repeated per culture row: kept
        row("m5", nature="Echange"),
        row("m6", surf=0),
    ])
    assert sorted(qualifying_sales(dvf).index.map(dvf["id_mutation"].get)) == ["m1", "m3", "m4"]


def test_commune_with_nine_sales_has_no_price():
    sales = pd.DataFrame({"com": ["97301"] * 9 + ["97302"] * 10, "eur_m2": [2000.0] * 19})
    p = commune_prices(sales).set_index("com")
    assert pd.isna(p.loc["97301", "price"]) and p.loc["97301", "n_sales"] == 9
    assert p.loc["97302", "price"] == 2000 and p.loc["97302", "n_sales"] == 10


def test_missing_census_indicator_stays_null():
    raw = pd.DataFrame({
        "IRIS": ["973020101"], "P22_CHOM1564": [None], "P22_ACT1564": [100.0],
        "P22_NSCOL15P_DIPLMIN": [10.0], "P22_NSCOL15P": [0.0],
        "P22_RP_PROP": [30.0], "P22_RP": [60.0], "P22_RP_HABFOR": [None],
    })
    census = census_rates(raw)
    cells = pd.DataFrame({"id": ["a", "b"], "code_iris": ["973020101", "973990000"], "com": ["97302", "97399"]})
    prices = pd.DataFrame({"com": ["97302"], "price": pd.array([2000], dtype="Int64"), "n_sales": [10]})
    out = build(cells, prices, census).set_index("id")
    assert pd.isna(out.loc["a", "unemp"]) and pd.isna(out.loc["a", "nodip"]) and pd.isna(out.loc["a", "fortune_share"])
    assert out.loc["a", "owners"] == 50.0 and out.loc["a", "cy"] == 2022
    # cell in an area without census row: everything null, no zeros
    assert out.loc["b", ["unemp", "nodip", "owners", "cy", "price"]].isna().all()
    assert out.loc["b", "n_sales"] == 0
