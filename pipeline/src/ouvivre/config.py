"""Single place for paths and tunable constants. Territory chosen by env OUVIVRE_DEP (default 973)."""
import json
import math
import os
from pathlib import Path

# One entry per department. osm: OSM extract name (data/raw/osm_<osm>.osm.pbf); iris: IGN CONTOURS-IRIS file tag;
# edu: department label in the Éducation nationale vocational-results dataset; utm (+ south): UTM zone of epsg, the
# browser rebuilds cells with it; port: local OSRM port (optional accuracy check only).
TERRITORIES = {
    "973": {"name": "Guyane", "region": "Guyane", "epsg": 2972, "osm": "guyane", "iris": "UTM22RGFG95_GUF", "edu": "GUYANE",
            "port": 5001, "utm": 22, "center": [-52.33, 4.93], "zoom": 12},
    "971": {"name": "Guadeloupe", "region": "Guadeloupe", "epsg": 5490, "osm": "guadeloupe", "iris": "RGAF09UTM20_GLP", "edu": "GUADELOUPE",
            "port": 5002, "utm": 20, "center": [-61.55, 16.2], "zoom": 10},
    "972": {"name": "Martinique", "region": "Martinique", "epsg": 5490, "osm": "martinique", "iris": "RGAF09UTM20_MTQ", "edu": "MARTINIQUE",
            "utm": 20, "center": [-61.02, 14.64], "zoom": 10},
    "974": {"name": "La Réunion", "region": "La Réunion", "epsg": 2975, "osm": "reunion", "iris": "RGR92UTM40S_REU", "edu": "LA REUNION",
            "utm": 40, "south": True, "center": [55.53, -21.13], "zoom": 10},
}
# Mainland departments (pipeline/departements.json, from scripts/departements.py): ETRS89 / UTM zone of the department,
# OSM cut from the France extract around the department plus AREA_BUFFER_KM (scripts/extract_departements.sh), so drive
# times see amenities and roads across department borders.
AREA_BUFFER_KM = 40
_MAINLAND = json.loads((Path(__file__).resolve().parents[2] / "departements.json").read_text())


def _buffered(bbox: list[float]) -> list[float]:
    x0, y0, x1, y1 = bbox
    dy = AREA_BUFFER_KM / 111.0
    dx = AREA_BUFFER_KM / (111.0 * math.cos(math.radians((y0 + y1) / 2)))
    return [round(x0 - dx, 4), round(y0 - dy, 4), round(x1 + dx, 4), round(y1 + dy, 4)]


for _d in _MAINLAND:
    TERRITORIES[_d["code"]] = {
        "name": _d["name"], "region": _d["region"], "epsg": 25800 + _d["utm"], "utm": _d["utm"], "osm": f"dep_{_d['code']}",
        "iris": "LAMB93_FXX", "edu": _d["edu"], "bbox": _d["bbox"], "area_bbox": _buffered(_d["bbox"]),
        "center": [round((_d["bbox"][0] + _d["bbox"][2]) / 2, 3), round((_d["bbox"][1] + _d["bbox"][3]) / 2, 3)], "zoom": 9,
    }

DEP = os.environ.get("OUVIVRE_DEP", "973")
T = TERRITORIES[DEP]


def _overlaps(a: list[float], b: list[float]) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


# Departments whose amenities count for DEP: overseas, the department itself; mainland, every department whose
# bounding box meets DEP's buffered one.
AREA = [d for d, t in TERRITORIES.items() if "bbox" in t and _overlaps(t["bbox"], T["area_bbox"])] if "area_bbox" in T else [DEP]

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
RAW = DATA / "raw"
STAGES = DATA / "stages" / DEP  # one parquet per stage: column `id` + the stage's fields
AREA_CACHE = DATA / "stages" / T["osm"]  # roads and water of the OSM extract
WEB_ROOT = ROOT / "web" / "public"
SITE_URL = "https://yoransys.github.io/ou-vivre/"  # public address: sitemap.xml and canonical URLs
WEB_PUBLIC = WEB_ROOT / DEP
SCHEMA = ROOT / "schema" / "cells.json"
CATEGORIES = ROOT / "pipeline" / "categories.yaml"

EPSG = T["epsg"]
CELL_M = 200
NO_ROAD_ACCESS_M = 500  # also the available-area limit (user rule)
MAJOR_ROAD_BUFFER_M = 150
MAJOR_ROAD_TAGS = ("motorway", "trunk")
# National roads by ref: "N <n>" (RN1/RN2 are tagged primary in Guyane) and Corsica's former national roads, now
# two-digit routes territoriales "T 10".."T 50" (three-digit T roads are their branches).
MAJOR_ROAD_REF_PATTERN = r"(?:^|;)\s*(?:N \d|T \d\d(?!\d))"
INFORMAL_IRIS_SHARE = 10.0  # % of main residences that are makeshift dwellings (INSEE RP, P22_RP_HABFOR)
DVF_YEARS = (2021, 2022, 2023, 2024, 2025)
DVF_MIN_SALES = 10

DRIVABLE_TAGS = (
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
    "residential", "living_street", "service",  # track excluded: forest pistes
    "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link",
)

OSM_URL = f"https://download.geofabrik.de/europe/france/{T['osm']}-latest.osm.pbf"  # overseas; mainland: extract
DVF_URL = "https://files.data.gouv.fr/geo-dvf/latest/csv/{year}/departements/" + DEP + ".csv.gz"
OSRM_URL = f"http://localhost:{T.get('port', 5000)}"  # optional check only; 5000 is taken by macOS AirPlay
AVAILABLE_ROAD_M = NO_ROAD_ACCESS_M  # cells farther from a drivable road are dropped from the output
COMMUNES_URL = f"https://geo.api.gouv.fr/departements/{DEP}/communes?format=geojson&geometry=contour"
