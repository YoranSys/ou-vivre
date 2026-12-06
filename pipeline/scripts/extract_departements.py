"""Cut data/raw/osm_dep_<code>.osm.pbf (department + AREA_BUFFER_KM) from the France extract with osmium-tool.

osmium cuts several extracts per pass over the 5 GB file; memory grows with each extract, hence batches.
A batch's files appear in data/raw only once the batch is complete. Run: uv run python scripts/extract_departements.py
"""
import json
import shutil
import subprocess
import sys
import time

from ouvivre.config import RAW, TERRITORIES

BATCH = 12


def main() -> None:
    france = RAW / "osm_france.osm.pbf"
    todo = [(d, t) for d, t in TERRITORIES.items() if "area_bbox" in t and not (RAW / f"osm_{t['osm']}.osm.pbf").exists()]
    tmp = RAW / "extract_tmp"
    for i in range(0, len(todo), BATCH):
        batch = todo[i : i + BATCH]
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        cfg = tmp / "config.json"
        cfg.write_text(json.dumps({"directory": str(tmp), "extracts": [
            {"output": f"osm_{t['osm']}.osm.pbf", "bbox": t["area_bbox"]} for _, t in batch]}))
        t0 = time.time()
        # simple strategy: one pass; ways crossing the box edge lose their outside part (the edge is the buffer's far side)
        subprocess.run(["osmium", "extract", "--strategy", "simple", "-c", str(cfg), str(france), "--overwrite"], check=True)
        for _, t in batch:
            (tmp / f"osm_{t['osm']}.osm.pbf").rename(RAW / f"osm_{t['osm']}.osm.pbf")
        print(f"batch {i // BATCH + 1}: {[d for d, _ in batch]} in {time.time() - t0:.0f} s", flush=True)
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
