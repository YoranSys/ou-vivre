"""Download helper: fetch once into data/raw/, skip when present."""
from pathlib import Path

import os
import subprocess

import requests

from .config import DEP, DVF_URL, DVF_YEARS, OSM_URL, RAW, T


def fetch(url: str, name: str | None = None) -> Path:
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / (name or url.rsplit("/", 1)[-1])
    if path.exists() and path.stat().st_size > 0:
        return path
    tmp = path.with_suffix(path.suffix + f".{os.getpid()}.part")  # parallel builds may fetch the same file
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    tmp.rename(path)
    return path


def osm() -> Path:
    """Overseas: the Geofabrik extract. Mainland: the department plus its buffer, cut from the France extract
    (scripts/extract_departements.py cuts them all in a few passes; this cuts one when missing)."""
    if "area_bbox" not in T:
        return fetch(OSM_URL, f"osm_{T['osm']}.osm.pbf")
    path = RAW / f"osm_{T['osm']}.osm.pbf"
    if not path.exists():
        france = fetch("https://download.geofabrik.de/europe/france-latest.osm.pbf", "osm_france.osm.pbf")
        bbox = ",".join(map(str, T["area_bbox"]))
        subprocess.run(["osmium", "extract", "-b", bbox, str(france), "-o", str(path), "--overwrite"], check=True)
    return path


def dvf() -> list[Path]:
    """DVF per year; none for Alsace-Moselle (57, 67, 68) and Mayotte, which DVF does not cover."""
    out = []
    for y in DVF_YEARS:
        try:
            out.append(fetch(DVF_URL.format(year=y), f"dvf_{DEP}_{y}.csv.gz"))
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code != 404:
                raise
    return out


if __name__ == "__main__":
    print(osm())
    for p in dvf():
        print(p)
