"""Map background ("ghost map") built from player positions in the data, so no Riot assets are needed.

Image row 0 is the top of the map (max y), column 0 is min x.
"""
import os
import numpy as np
import pandas as pd


def positions(derived, map_name):
    """All known positions on a map: ability casts, killers, victims, freeze-time positions."""
    filt = [("map", "==", map_name)]
    c = pd.read_parquet(os.path.join(derived, "casts.parquet"), columns=["x", "y", "sx", "sy"], filters=filt)
    k = pd.read_parquet(os.path.join(derived, "kills.parquet"), columns=["x", "y", "vx", "vy"], filters=filt)
    lo = pd.read_parquet(os.path.join(derived, "loadouts.parquet"), columns=["x", "y"], filters=filt)
    pts = pd.concat([
        pd.DataFrame({"x": c.sx.fillna(c.x), "y": c.sy.fillna(c.y)}),
        k[["x", "y"]], k[["vx", "vy"]].set_axis(["x", "y"], axis=1), lo,
    ]).dropna()
    return pts


# No VALORANT map is wider than this (cm). Positions further than half of it from the median are
# off-map samples (on Haven and Icebox about 1% of the points sit some 500 m away) and must not set the extent.
MAX_MAP_SPAN = 30000


def extent_of(pts, pad=300):
    mx, my = pts.x.median(), pts.y.median()
    near = pts[((pts.x - mx).abs() < MAX_MAP_SPAN / 2) & ((pts.y - my).abs() < MAX_MAP_SPAN / 2)]
    x0, x1 = near.x.quantile(.001) - pad, near.x.quantile(.999) + pad
    y0, y1 = near.y.quantile(.001) - pad, near.y.quantile(.999) + pad
    # square extent, so 1 px = same cm on both axes
    side = max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return [cx - side / 2, cx + side / 2, cy - side / 2, cy + side / 2]


def ghost_image(derived, map_name, size=1000):
    """Returns (RGB uint8 image, extent [xmin, xmax, ymin, ymax])."""
    pts = positions(derived, map_name)
    ext = extent_of(pts)
    h, _, _ = np.histogram2d(pts.y, pts.x, bins=size, range=[[ext[2], ext[3]], [ext[0], ext[1]]])
    # light blur to close the gaps between samples
    k = np.zeros_like(h)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            k += np.roll(np.roll(h, dy, 0), dx, 1)
    v = np.log1p(k)
    v = np.clip(v / np.quantile(v[v > 0], .98), 0, 1) ** .6 if (v > 0).any() else v
    v = v[::-1]  # row 0 = max y
    bg = np.array([18, 22, 28], float)
    fg = np.array([200, 214, 229], float)
    img = (bg + (fg - bg) * v[..., None]).astype(np.uint8)
    return img, ext
