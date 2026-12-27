#!/usr/bin/env python3
"""
Build the review snapshot: site/index.html with the data embedded, as one
self-contained HTML file (no Leaflet, no data files, no map tiles: Claude
artifacts can't load them, so the page falls back to its built-in coastline
and dot maps).

    python3 site/prototype/build.py                      # site/data/*.json -> out
    python3 site/prototype/build.py --data site/prototype/snapshot_2026-12-19.json

Writes site/prototype/out/index.html (not committed). This is what gets
republished to Will's private review artifact. The live site is site/index.html
itself, which loads site/data/latest.json and bathing.json when served.
"""
import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
MARK = "window.EMBED = null; /*EMBED*/"


def build(data_path, land_path=SITE / "assets" / "land_chichester.json", page=SITE / "index.html",
          bathing_path=None):
    """bathing_path: site/data/bathing.json for the "All UK" section (hidden if missing)."""
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    bathing = None
    if bathing_path and Path(bathing_path).exists():
        bathing = json.loads(Path(bathing_path).read_text(encoding="utf-8"))
    land = json.loads(Path(land_path).read_text(encoding="utf-8"))
    embed = {"DATA": data, "BATH": bathing, "LAND": land}
    dump = json.dumps(embed, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    html = page.read_text(encoding="utf-8")
    assert MARK in html, "site/index.html lost its EMBED marker"
    html = re.sub(r"<!--LEAFLET-->.*?<!--/LEAFLET-->", "", html, flags=re.S)
    return html.replace(MARK, "window.EMBED = " + dump + ";")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(SITE / "data" / "latest.json"))
    ap.add_argument("--bathing", default=str(SITE / "data" / "bathing.json"))
    ap.add_argument("--out", default=str(HERE / "out" / "index.html"))
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(a.data, bathing_path=a.bathing), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
