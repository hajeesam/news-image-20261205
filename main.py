# main.py — entrypoint for news-image-20261205.
# Reads stories.json (verified 5 Dec 2026 world news), renders the
# 1024x1024 newspaper front page with render.py, and writes it to
# /output/entry.png (or $MAKEFUN_OUTPUT_DIR when set, for local runs).
# Standard library only, no network, no clock, no randomness:
# two runs write byte-identical output.

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from render import render_entry


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "stories.json"), "r", encoding="utf-8") as f:
        data = json.load(f)
    png = render_entry(data)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    with open(out_path, "wb") as f:
        f.write(png)
    print(f"wrote {out_path} ({len(png)} bytes)")


if __name__ == "__main__":
    main()
