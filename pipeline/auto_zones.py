"""First-pass callout zones for a map, generated from Riot's callout points.

Usage: python pipeline/auto_zones.py <map> [--force] [--grow N]
  --grow N  widen the walkable area by N cells (50 cm each) first: for maps with only a few games
Reads zones/callouts/<map>.json, writes zones/<map>.json (refine it afterwards in the zone editor).

How: every walkable cell of the map goes to the nearest callout *walking along the map*
(multi-source BFS on the walkable grid), so zones never cross walls.
Each zone also gets the defender Operator style ("aggressive" / "passive") listed in the callouts file;
zones not listed there get a first guess from walking distances to the two spawns (review it in the editor).
"""
import json, os, sys
from collections import deque
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(__file__))
from mapbg import positions, extent_of

RES = 50  # cm per grid cell
AGGRESSIVE_SHARE = 0.35


def walkable(pts, ext, grow=0):
    nx = int(np.ceil((ext[1] - ext[0]) / RES)); ny = int(np.ceil((ext[3] - ext[2]) / RES))
    h, _, _ = np.histogram2d(pts.y, pts.x, bins=[ny, nx], range=[[ext[2], ext[3]], [ext[0], ext[1]]])
    m = h >= 2
    def shift_or(a):
        o = a.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                o |= np.roll(np.roll(a, dy, 0), dx, 1)
        return o
    def shift_and(a):
        o = a.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                o &= np.roll(np.roll(a, dy, 0), dx, 1)
        return o
    m = shift_and(shift_or(m))  # closing: fills the gaps between samples, keeps walls
    for _ in range(grow):       # sparse maps (few games): widen the walkable area so callouts connect
        m = shift_or(m)
    # keep only the largest connected area (drops stray samples outside the map)
    best, seen = None, np.zeros_like(m)
    for r, c in np.argwhere(m):
        if seen[r, c]:
            continue
        _, d = bfs(m, [(r, c)])
        comp = np.isfinite(d)
        seen |= comp
        if best is None or comp.sum() > best.sum():
            best = comp
        if best.sum() > m.sum() / 2:
            break
    return best


def to_cell(x, y, ext):
    return int((y - ext[2]) // RES), int((x - ext[0]) // RES)


def to_game(r, c, ext):
    return ext[0] + (c + .5) * RES, ext[2] + (r + .5) * RES


def snap(m, r, c):
    if m[r, c]:
        return r, c
    rr, cc = np.nonzero(m)
    i = np.argmin((rr - r) ** 2 + (cc - c) ** 2)
    return rr[i], cc[i]


def bfs(m, seeds):
    """Multi-source BFS. Returns (label, distance) grids; -1 = unreachable."""
    lab = np.full(m.shape, -1, int); dist = np.full(m.shape, np.inf)
    q = deque()
    for i, (r, c) in enumerate(seeds):
        if lab[r, c] == -1:
            lab[r, c] = i; dist[r, c] = 0; q.append((r, c))
    nb = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    while q:
        r, c = q.popleft()
        for dr, dc in nb:
            rr, cc = r + dr, c + dc
            if 0 <= rr < m.shape[0] and 0 <= cc < m.shape[1] and m[rr, cc] and lab[rr, cc] == -1:
                lab[rr, cc] = lab[r, c]; dist[rr, cc] = dist[r, c] + (1.414 if dr and dc else 1); q.append((rr, cc))
    return lab, dist


def simplify(pts, tol):
    """Douglas-Peucker."""
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    ab = b - a
    n = np.hypot(*ab) or 1e-9
    d = np.abs(ab[0] * (pts[:, 1] - a[1]) - ab[1] * (pts[:, 0] - a[0])) / n
    i = int(np.argmax(d))
    if d[i] > tol:
        return np.vstack([simplify(pts[:i + 1], tol)[:-1], simplify(pts[i:], tol)])
    return np.array([a, b])


def outline(mask, ext):
    """Largest outer contour of a boolean mask, in game coordinates."""
    pad = np.pad(mask.astype(float), 1)
    fig, ax = plt.subplots()
    cs = ax.contour(pad, levels=[.5])
    plt.close(fig)
    polys = [q for p in cs.get_paths() for q in p.to_polygons() if len(q) > 3]
    if not polys:
        return None
    area = lambda q: abs(np.sum(q[:-1, 0] * q[1:, 1] - q[1:, 0] * q[:-1, 1])) / 2
    best = max(polys, key=area)
    ring = best
    k = int(np.argmax(np.hypot(*(ring - ring[0]).T)))  # closed ring: split at the farthest point
    v = np.vstack([simplify(ring[:k + 1], 1.2)[:-1], simplify(ring[k:], 1.2)[:-1]]) - 1  # undo pad; (col, row)
    return [[round(ext[0] + (c + .5) * RES), round(ext[2] + (r + .5) * RES)] for c, r in v]


def main():
    map_name = sys.argv[1].lower()
    out_path = os.path.join("zones", f"{map_name}.json")
    if os.path.exists(out_path) and "--force" not in sys.argv:
        sys.exit(f"{out_path} exists (your edits?). Use --force to overwrite.")
    co = json.load(open(os.path.join("zones", "callouts", f"{map_name}.json"), encoding="utf-8"))["callouts"]
    pts = positions("derived", map_name)
    ext = extent_of(pts)
    grow = int(sys.argv[sys.argv.index("--grow") + 1]) if "--grow" in sys.argv else 0
    m = walkable(pts, ext, grow)
    def nm(sup, reg):
        if reg == "Spawn" and sup.startswith(("Attacker", "Defender")):
            return sup.split()[0] + " Spawn"
        return f"{sup.replace(' Side', '')} {reg}"
    merged = {}
    for sup, reg, x, y in co:  # Riot sometimes gives two callouts the same point: one zone, both names
        key = (round(x), round(y))
        merged[key] = (merged[key][0] + " / " + nm(sup, reg), x, y) if key in merged else (nm(sup, reg), x, y)
    names = [v[0] for v in merged.values()]
    co = [(None, None, v[1], v[2]) for v in merged.values()]
    seeds = [snap(m, *to_cell(x, y, ext)) for _, _, x, y in co]
    lab, _ = bfs(m, seeds)
    styles = json.load(open(os.path.join("zones", "callouts", f"{map_name}.json"), encoding="utf-8")).get("op_style", {})
    _, d_att = bfs(m, [seeds[names.index("Attacker Spawn")]])
    _, d_def = bfs(m, [seeds[names.index("Defender Spawn")]])
    guessed = []
    zones = []
    for i, name in enumerate(names):
        poly = outline(lab == i, ext)
        if not poly:
            print("no area for", name); continue
        style = styles.get(name)
        if style is None:
            # first guess, tuned on Ascent against hand labels (21/22 right): sites are passive; elsewhere a
            # defender Op is aggressive once it stands past 35% of the walk from defender to attacker spawn
            r, c = seeds[i]
            share = d_def[r, c] / (d_def[r, c] + d_att[r, c])
            style = "passive" if name.endswith("Site") or share <= AGGRESSIVE_SHARE else "aggressive"
            guessed.append(name)
        zones.append(dict(name=name, kind="callout", op_style=style, points=poly))
        print(f"{name:20s} {str(style):10s} {len(poly):3d} vertices  cells={int((lab == i).sum())}")
    if guessed:
        print(f"Op style guessed from spawn distance for {len(guessed)} zones: review them in the editor.")
    source = "auto_zones.py from Riot callouts" + (f" (approximate: few games, walkable area grown by {grow * RES // 100} m)" if grow else "")
    json.dump(dict(map=map_name, version=1, units="cm", source=source, approximate=bool(grow), zones=zones),
              open(out_path, "w", encoding="utf-8"), indent=1)
    print("wrote", out_path)


if __name__ == "__main__":
    main()
