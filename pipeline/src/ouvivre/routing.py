"""Car drive time to the nearest amenity, on an in-process OSM road graph (design D1, D2 of add-fast-routing-france).

One Dijkstra per category, run on the reversed graph from every amenity at once, gives each road node its time to
the nearest amenity. A cell or an amenity sits on its nearest graph node; as in OSRM, the snap adds no time.
"""
from dataclasses import dataclass
from functools import cache

import numpy as np
import osmium
from pyproj import Transformer
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from .config import DRIVABLE_TAGS, EPSG
from .download import osm

# OSRM car profile (car.lua) default speeds, km/h. A numeric maxspeed tag replaces them, times MAXSPEED_FACTOR.
SPEED_KMH = {
    "motorway": 90, "motorway_link": 45, "trunk": 85, "trunk_link": 40, "primary": 65, "primary_link": 30,
    "secondary": 55, "secondary_link": 25, "tertiary": 40, "tertiary_link": 20, "unclassified": 25,
    "residential": 25, "living_street": 10, "service": 15,
}
MAXSPEED_FACTOR = 0.8
MIN_COMPONENT = 200  # strongly connected components smaller than this (dead-end one-way bits) are left out


@dataclass
class Graph:
    rev: csr_matrix  # reversed edges, weights in seconds
    tree: cKDTree  # over the usable nodes, metric CRS
    nodes: np.ndarray  # graph index of each tree point


def speed_kmh(tags) -> float:
    ms = tags.get("maxspeed", "")
    return int(ms) * MAXSPEED_FACTOR if ms.isdigit() else SPEED_KMH[tags["highway"]]


def direction(tags) -> int:
    """1 forward only, -1 backward only, 0 both ways."""
    ow = tags.get("oneway", "")
    if ow in ("yes", "1", "true"):
        return 1
    if ow == "-1":
        return -1
    if ow == "no":
        return 0
    return 1 if tags["highway"] == "motorway" or tags.get("junction") == "roundabout" else 0


def build(x: np.ndarray, y: np.ndarray, u: np.ndarray, v: np.ndarray, kmh: np.ndarray, min_component: int = MIN_COMPONENT) -> Graph:
    """Graph from node coordinates (metric) and directed edges u -> v at kmh."""
    n = len(x)
    sec = np.hypot(x[u] - x[v], y[u] - y[v]) / (kmh / 3.6)
    g = csr_matrix((sec, (u, v)), shape=(n, n))
    _, lab = connected_components(g, directed=True, connection="strong")
    usable = np.flatnonzero(np.bincount(lab)[lab] >= min_component)
    return Graph(rev=g.T.tocsr(), tree=cKDTree(np.c_[x[usable], y[usable]]), nodes=usable)


@cache
def graph() -> Graph:
    """Road graph of the territory's OSM extract (the whole area, all departments)."""
    index, lon, lat, u, v, kmh = {}, [], [], [], [], []

    def node(n) -> int:
        k = index.get(n.ref)
        if k is None:
            k = index[n.ref] = len(lon)
            lon.append(n.location.lon)
            lat.append(n.location.lat)
        return k

    fp = osmium.FileProcessor(str(osm())).with_locations().with_filter(osmium.filter.KeyFilter("highway"))
    for o in fp:
        if not o.is_way() or o.tags.get("highway") not in DRIVABLE_TAGS or len(o.nodes) < 2:
            continue
        try:
            ids = [node(n) for n in o.nodes]
        except osmium.InvalidLocationError:
            continue
        s, d = speed_kmh(o.tags), direction(o.tags)
        for a, b in zip(ids, ids[1:]):
            if d >= 0:
                u.append(a); v.append(b); kmh.append(s)
            if d <= 0:
                u.append(b); v.append(a); kmh.append(s)
    x, y = Transformer.from_crs(4326, EPSG, always_xy=True).transform(np.array(lon), np.array(lat))
    return build(np.asarray(x), np.asarray(y), np.array(u), np.array(v), np.array(kmh, dtype=float))


def snap(g: Graph, xy: np.ndarray) -> np.ndarray:
    """Graph node nearest to each point (metric coordinates, shape (n, 2))."""
    return g.nodes[g.tree.query(xy)[1]]


def nearest_minutes(g: Graph, cell_nodes: np.ndarray, amenity_xy: np.ndarray) -> np.ndarray:
    """Per cell node: drive minutes (ceiled) to the nearest amenity; NaN when none is reachable."""
    out = np.full(len(cell_nodes), np.nan)
    if not len(amenity_xy):
        return out
    sec = dijkstra(g.rev, indices=np.unique(snap(g, amenity_xy)), min_only=True)[cell_nodes]
    ok = np.isfinite(sec)
    out[ok] = np.ceil(sec[ok] / 60)
    return out
