"""Write pipeline/departements.json: metropolitan departments (Corsica included) with region, Éducation nationale label,
UTM zone and the bounding box of their communes (WGS84). Run once: uv run python scripts/departements.py
"""
import difflib
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import requests

from ouvivre.config import ROOT
from ouvivre.download import fetch

GEO = "https://geo.api.gouv.fr"
EDU = ("https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/"
       "fr-en-indicateurs-de-resultat-des-lycees-denseignement-professionnels/records?select=departement&group_by=departement&limit=200")


def key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z]", "", s.replace("HAUTE", "HTE"))


def main() -> None:
    regions = {r["code"]: r["nom"] for r in requests.get(f"{GEO}/regions", timeout=60).json()}
    deps = [d for d in requests.get(f"{GEO}/departements", timeout=60).json()
            if len(d["code"]) == 2]  # metropolitan France: overseas codes have 3 digits
    edu = [r["departement"] for r in requests.get(EDU, timeout=60).json()["results"]]
    edu_by_key = {key(e): e for e in edu}

    def one(d: dict) -> dict:
        url = f"{GEO}/departements/{d['code']}/communes?format=geojson&geometry=contour"
        g = gpd.read_file(fetch(url, f"communes_{d['code']}.geojson"))  # same cache file as land.land()
        x0, y0, x1, y1 = g.total_bounds
        k = difflib.get_close_matches(key(d["nom"]), edu_by_key, n=1, cutoff=0.8)
        return {"code": d["code"], "name": d["nom"], "region": regions[d["codeRegion"]],
                "edu": edu_by_key[k[0]] if k else None, "utm": int((x0 + x1) / 2 // 6) + 31,
                "bbox": [round(v, 4) for v in (x0, y0, x1, y1)]}

    with ThreadPoolExecutor(8) as ex:
        out = list(ex.map(one, deps))
    missing = [d["name"] for d in out if not d["edu"]]
    dup = {d["edu"] for d in out if d["edu"] and sum(e["edu"] == d["edu"] for e in out) > 1}
    print(f"{len(out)} departments; no Éducation nationale label: {missing}; duplicate labels: {dup}")
    (ROOT / "pipeline" / "departements.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))


if __name__ == "__main__":
    main()
