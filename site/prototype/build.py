#!/usr/bin/env python3
"""
Build the prototype page (one self-contained HTML file) from the template.

    python3 site/prototype/build.py                      # site/data/latest.json -> out
    python3 site/prototype/build.py --data site/prototype/snapshot_2026-12-19.json

Writes site/prototype/out/index.html (not committed). This is what gets
republished to Will's private review artifact.
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(data_path, land_path=HERE / "land_chichester.json", template=HERE / "template.html",
          bathing_path=None):
    """bathing_path: site/data/bathing.json for the "All UK" section (hidden if missing)."""
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    bathing = None
    if bathing_path and Path(bathing_path).exists():
        bathing = json.loads(Path(bathing_path).read_text(encoding="utf-8"))
    land = json.loads(Path(land_path).read_text(encoding="utf-8"))
    dump = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    html = template.read_text(encoding="utf-8")
    assert "__DATA__" in html and "__LAND__" in html
    return (html.replace("__DATA__", dump(data)).replace("__LAND__", dump(land))
            .replace("__BATHING__", dump(bathing)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE.parent / "data" / "latest.json"))
    ap.add_argument("--bathing", default=str(HERE.parent / "data" / "bathing.json"))
    ap.add_argument("--out", default=str(HERE / "out" / "index.html"))
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(a.data, bathing_path=a.bathing), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
