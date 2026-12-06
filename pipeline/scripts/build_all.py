"""Build many departments in parallel, one process each (one core per process): uv run python scripts/build_all.py [-j N] [dep ...]

Mainland departments wait for their OSM extract (scripts/extract_departements.py may still be cutting them).
Logs: data/logs/<dep>.log. Ends by rewriting web/public/territories.json once.
"""
import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from ouvivre.config import DATA, RAW, TERRITORIES


EXPORT_ONLY = False


def build(dep: str) -> tuple[str, int, float, str]:
    t = TERRITORIES[dep]
    if "area_bbox" in t and not EXPORT_ONLY:
        while not (RAW / f"osm_{t['osm']}.osm.pbf").exists():
            time.sleep(10)
    log = DATA / "logs" / f"{dep}.log"
    t0 = time.time()
    with open(log, "w") as f:
        rc = subprocess.run([sys.executable, "-m", "ouvivre.run", *([] if EXPORT_ONLY else ["--all"])], env={**os.environ, "OUVIVRE_DEP": dep},
                            stdout=f, stderr=subprocess.STDOUT).returncode
    last = [l for l in log.read_text().splitlines() if l.strip() and "Warning" not in l][-1:]
    return dep, rc, time.time() - t0, last[0] if last else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-j", type=int, default=6)
    ap.add_argument("--export-only", action="store_true", help="merge and export only (stages already built)")
    ap.add_argument("deps", nargs="*")
    a = ap.parse_args()
    global EXPORT_ONLY
    EXPORT_ONLY = a.export_only
    deps = a.deps or list(TERRITORIES)
    (DATA / "logs").mkdir(parents=True, exist_ok=True)
    t0, failed = time.time(), []
    with ThreadPoolExecutor(a.j) as ex:
        for dep, rc, sec, last in ex.map(build, deps):
            print(f"{dep:>3} {'ok ' if rc == 0 else 'ERR'} {sec:5.0f} s  {last}", flush=True)
            if rc:
                failed.append(dep)
    from ouvivre.run import write_territories

    write_territories()
    print(f"{len(deps) - len(failed)}/{len(deps)} built in {time.time() - t0:.0f} s; failed: {failed}")


if __name__ == "__main__":
    main()
