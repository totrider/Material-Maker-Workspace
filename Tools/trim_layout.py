"""Print or write the strip rectangles of a trim sheet made with Trim Layout + Trim Strip Select.

    python Tools\trim_layout.py Textures\Surfaces\Trims\Trims_Stone_Stylized_01.ptex [--write]

For each strip it gives the vertical range in UV (v from the TOP of the image, v_bottom_up as Unity/Blender
use it, 0 at the bottom) and in pixels at 512 and 1024, plus the kind chosen in the strip. Use it to place UVs
on trim geometry: a strip's whole U range (0..1) repeats along the geometry, V stays inside the strip
(shrink the V range by about 1 pixel at the top and bottom to avoid bleeding into the neighbouring strip).
--write saves <sheet>.layout.json next to the .ptex.
"""
import json
import sys
from pathlib import Path

KINDS = ["Bead", "Cove", "Plate", "Rivets", "Steps", "Tiles"]  # alphabetical = dropdown index


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    path = Path(sys.argv[1])
    d = json.loads(path.read_text())
    nodes = {n["name"]: n for n in d["nodes"]}
    layout = [n for n in d["nodes"] if n.get("type") == "graph" and "w1" in n.get("parameters", {}) and "w6" in n["parameters"]]
    if not layout:
        print("no Trim Layout node found")
        return 1
    weights = [float(layout[0]["parameters"]["w%d" % i]) for i in range(1, 7)]
    total = sum(weights)
    out = {"sheet": path.stem, "note": "v_top is measured from the TOP of the image; v_up = 1 - v_top (Unity/Blender).", "strips": []}
    top = 0.0
    for i, w in enumerate(weights, 1):
        h = w / total
        strip = nodes.get("strip_%d" % i)
        kind = None
        if strip is not None:
            k = strip["parameters"].get("kind")
            if isinstance(k, (int, float)) and 0 <= int(k) < len(KINDS):
                kind = KINDS[int(k)]
        s = {"strip": i, "kind": kind, "v_top_from": round(top, 5), "v_top_to": round(top + h, 5),
             "v_up_from": round(1 - top - h, 5), "v_up_to": round(1 - top, 5),
             "px512": [round(top * 512), round((top + h) * 512)], "px1024": [round(top * 1024), round((top + h) * 1024)]}
        out["strips"].append(s)
        top += h
    print(json.dumps(out, indent=2))
    if "--write" in sys.argv:
        target = path.with_suffix(".layout.json")
        target.write_text(json.dumps(out, indent=2))
        print("written", target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
