"""Builds a local, self-contained zone editor for one map.

Usage: python pipeline/zone_editor.py <map>
Writes out/zone_editor_<map>.html (git-ignored: it embeds a background built from the data).
Open it in a browser, draw the zones, export to zones/<map>.json (your own annotations: safe to commit).
"""
import base64, io, json, os, sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(__file__))
from mapbg import ghost_image

HERE = os.path.dirname(__file__)


def main():
    map_name = sys.argv[1].lower()
    img, ext = ghost_image("derived", map_name)
    buf = io.BytesIO()
    plt.imsave(buf, img, format="png")
    zones_path = os.path.join("zones", f"{map_name}.json")
    zones = json.load(open(zones_path, encoding="utf-8")) if os.path.exists(zones_path) else {"zones": []}
    html = open(os.path.join(HERE, "zone_editor_template.html"), encoding="utf-8").read()
    html = (html.replace("__IMAGE__", base64.b64encode(buf.getvalue()).decode())
                .replace("__EXTENT__", json.dumps([round(float(v), 1) for v in ext]))
                .replace("__ZONES__", json.dumps(zones))
                .replace("__MAP_TITLE__", map_name.capitalize())
                .replace("__MAP__", map_name))
    os.makedirs("out", exist_ok=True)
    out = os.path.join("out", f"zone_editor_{map_name}.html")
    open(out, "w", encoding="utf-8").write(html)
    print(f"Open {out} in your browser. Save the export as {zones_path}.")


if __name__ == "__main__":
    main()
