"""Zones drawn per map (zones/<map>.json): point-in-polygon labelling shared by the pipeline and the reports."""
import json, os
import numpy as np
from matplotlib.path import Path
from matplotlib.patches import Polygon

ZONE_COLORS = {"callout": "#4aa3ff", "op-aggressive": "#ff5d5d", "op-passive": "#ffb020", "other": "#a78bfa"}
OUTSIDE = "(outside zones)"


def _dist_to_polygon(p, poly):
    """Distance from each point (n, 2) to the boundary of a polygon (m, 2)."""
    a, b = poly, np.roll(poly, -1, axis=0)
    ab = b - a
    best = np.full(len(p), np.inf)
    for i in range(len(a)):
        ap = p - a[i]
        t = np.clip((ap @ ab[i]) / max(ab[i] @ ab[i], 1e-9), 0, 1)
        best = np.minimum(best, np.hypot(*(ap - np.outer(t, ab[i])).T))
    return best


class Zones:
    @classmethod
    def for_map(cls, map_name, root="zones"):
        return cls(os.path.join(root, f"{map_name}.json"))

    def __init__(self, path):
        self.zones = json.load(open(path, encoding="utf-8"))["zones"] if os.path.exists(path) else []
        for z in self.zones:
            z["path"] = Path(z["points"])
            p = np.array(z["points"], float)
            z["area"] = 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1)))

    def __bool__(self):
        return bool(self.zones)

    def label(self, xs, ys, kinds, snap=400):
        """Name of the smallest zone of the given kinds containing each point.

        Points outside every zone but within `snap` cm of one (spots against walls and boxes, where the
        reconstructed map has gaps) go to the nearest zone; farther points stay None.
        """
        pts = np.column_stack([np.asarray(xs, float), np.asarray(ys, float)])
        out = np.full(len(pts), None, dtype=object)
        best = np.full(len(pts), np.inf)
        cand = [z for z in self.zones if z["kind"] in kinds]
        if not len(pts) or not cand:
            return out
        for z in cand:
            inside = z["path"].contains_points(pts) & (z["area"] < best)
            out[inside] = z["name"]
            best[inside] = z["area"]
        miss = np.flatnonzero(out == None)  # noqa: E711 (object array)
        if snap and len(miss):
            dmin = np.full(len(miss), np.inf)
            for z in cand:
                d = _dist_to_polygon(pts[miss], np.asarray(z["points"], float))
                closer = d < dmin
                dmin[closer] = d[closer]
                out[miss[closer & (d <= snap)]] = z["name"]
        return out

    def draw(self, ax):
        for z in self.zones:
            col = ZONE_COLORS.get(z["kind"], "#fff")
            ax.add_patch(Polygon(z["points"], closed=True, fc=col + "22", ec=col, lw=1, zorder=1.5))
            cx, cy = np.mean(z["points"], axis=0)
            ax.text(cx, cy, z["name"], color="white", fontsize=7, ha="center", va="center", zorder=1.6, alpha=.85)


    def style_of(self, names):
        """Defender Op style of each callout name (None when unset)."""
        st = {z["name"]: z.get("op_style") for z in self.zones}
        return [st.get(n) for n in names]
