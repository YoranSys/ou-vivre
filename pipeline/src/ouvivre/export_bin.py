"""Compact binary cell file (design D4 of add-github-pages-hosting).

Layout, little endian:
    b"OVC1" | uint32 header length | header (UTF-8 JSON) | one array per header column, n values each

The file holds no geometry: a cell is the CELL_M square whose lower-left corner is (x0 + i*cell, y0 + j*cell)
in the territory's UTM projection (header "utm"). Its id is "<dep>_<x>_<y>".
Each column stores unsigned integers: value = round(real * scale). When the column is nullable, the type's
maximum value means null. "com" indexes the header "com" table; "excl" is a bit field over header "excl".
"""
import gzip
import json
import struct
from pathlib import Path

import numpy as np
import pandas as pd

MAGIC = b"OVC1"
TYPES = {"u8": np.uint8, "u16": np.uint16, "u32": np.uint32}
SCALE = {"unemp": 10, "nodip": 10, "owners": 10}  # one decimal kept


def _column(name: str, values: pd.Series) -> tuple[dict, np.ndarray]:
    scale = SCALE.get(name, 1)
    v = pd.to_numeric(values, errors="coerce").astype(float) * scale
    nulls = v.isna().to_numpy()
    ints = np.rint(v.fillna(0).to_numpy())
    if (ints < 0).any():
        raise ValueError(f"{name}: negative values cannot be stored")
    top = ints.max(initial=0)
    for t, dt in TYPES.items():
        sentinel = np.iinfo(dt).max
        if top < sentinel:  # the type's max stays free for null
            break
    else:
        raise ValueError(f"{name}: values too large")
    arr = np.where(nulls, sentinel, ints).astype(dt)
    return {"name": name, "type": t, "scale": scale, "null": int(sentinel) if nulls.any() else None}, arr


def encode(cells: pd.DataFrame, *, dep: str, epsg: int, utm: int, cell: int, reasons: tuple[str, ...], south: bool = False) -> bytes:
    """cells: the merged export columns (id, com, t_*, price, ..., excl), in the territory's projection ids."""
    xy = cells["id"].str.split("_", expand=True).iloc[:, 1:].astype(int).to_numpy()
    x0, y0 = int(xy[:, 0].min()), int(xy[:, 1].min())
    i, j = (xy[:, 0] - x0) // cell, (xy[:, 1] - y0) // cell
    if max(i.max(), j.max()) >= 2**16:
        raise ValueError("grid too wide for uint16 positions")
    com_table = sorted(cells["com"].dropna().unique().tolist())
    com_idx = cells["com"].map({c: k for k, c in enumerate(com_table)})
    excl_bits = cells["excl"].fillna("").map(
        lambda s: sum(1 << reasons.index(r) for r in s.split(",") if r))
    cols, arrays = [], []
    for name, values in [("i", pd.Series(i)), ("j", pd.Series(j)), ("com", com_idx),
                         *[(c, cells[c]) for c in cells.columns if c not in ("id", "com", "excl", "geometry")],
                         ("excl", excl_bits)]:
        meta, arr = _column(name, values.reset_index(drop=True))
        cols.append(meta)
        arrays.append(arr)
    header = {"v": 1, "dep": dep, "epsg": epsg, "utm": {"zone": utm, "south": south}, "cell": cell,
              "x0": x0, "y0": y0, "n": len(cells), "com": com_table, "excl": list(reasons), "cols": cols}
    h = json.dumps(header, separators=(",", ":")).encode()
    return MAGIC + struct.pack("<I", len(h)) + h + b"".join(a.astype(a.dtype.newbyteorder("<")).tobytes() for a in arrays)


def decode(buf: bytes) -> pd.DataFrame:
    """Inverse of encode, for tests: id, com, value columns, excl (comma-separated reasons)."""
    if buf[:4] != MAGIC:
        raise ValueError("not an OVC1 file")
    (hl,) = struct.unpack("<I", buf[4:8])
    h = json.loads(buf[8 : 8 + hl])
    off, n, out = 8 + hl, h["n"], {}
    for c in h["cols"]:
        dt = np.dtype(TYPES[c["type"]]).newbyteorder("<")
        a = np.frombuffer(buf, dtype=dt, count=n, offset=off).astype(float)
        off += n * dt.itemsize
        if c["null"] is not None:
            a[a == c["null"]] = np.nan
        out[c["name"]] = a / c["scale"]
    df = pd.DataFrame(out)
    x = h["x0"] + df.pop("i").astype(int) * h["cell"]
    y = h["y0"] + df.pop("j").astype(int) * h["cell"]
    df.insert(0, "id", [f"{h['dep']}_{a}_{b}" for a, b in zip(x, y)])
    df["com"] = df["com"].map(lambda k: None if np.isnan(k) else h["com"][int(k)])
    df["excl"] = df["excl"].astype(int).map(lambda b: ",".join(r for k, r in enumerate(h["excl"]) if b >> k & 1))
    return df


def write(cells: pd.DataFrame, path: Path, **kw) -> int:
    """Write the gzip-compressed binary file; returns its size in bytes."""
    path.write_bytes(gzip.compress(encode(cells, **kw), compresslevel=9, mtime=0))
    return path.stat().st_size
