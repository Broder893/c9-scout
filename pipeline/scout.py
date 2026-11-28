"""Scouting report: Sentinel setup utility + Operator profile for one team on one map.

Usage: python pipeline/scout.py "<team name>" <map>
Reads derived/ and, if present, zones/<map>.json (drawn with zone_editor.py). Writes out/.
Without a zones file, recurring spots are found on a 4 m grid instead of named callouts.
"""
import json, os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(__file__))
from mapbg import ghost_image
from zones import Zones, OUTSIDE

SENTINEL_SETUP = {
    "trapwire": "Cypher trapwire", "spycam": "Cypher camera", "cyber-cage": "Cypher cage",
    "alarmbot": "KJ alarmbot", "turret": "KJ turret", "nanoswarm": "KJ nanoswarm",
    "trademark": "Chamber trip", "rendezvous": "Chamber TP",
    "razorvine": "Vyse razorvine", "shear": "Vyse shear", "arc-rose": "Vyse arc rose",
    "gravnet": "Deadlock gravnet", "sonic-sensor": "Deadlock sensor", "barrier-mesh": "Deadlock mesh",
}
CELL = 400          # cm, grid fallback when there are no zones
SETUP_WINDOW = 5    # s after freeze time ends: later casts are not "setup"


def load(d):
    return {n: pd.read_parquet(os.path.join(d, f"{n}.parquet"))
            for n in ("rounds", "loadouts", "casts", "kills", "teams")}


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "–"


def main():
    derived, out = "derived", "out"
    team_name, map_name = sys.argv[1], sys.argv[2].lower()
    os.makedirs(out, exist_ok=True)
    zones = Zones(os.path.join("zones", f"{map_name}.json"))
    D = load(derived)
    teams, rounds = D["teams"], D["rounds"]
    ids = set(teams.loc[teams.team_name == team_name, "team_id"])
    if not ids:
        sys.exit(f"Team not found: {team_name}")
    R = rounds[rounds["map"] == map_name].copy()
    freeze = dict(zip(zip(R.game_id, R["round"]), R.freeze_end))

    def on_map(df):
        df = df[df["map"] == map_name].copy()
        df["key"] = list(zip(df.game_id, df["round"]))
        if "ts" in df:
            df["t_rel"] = [t - freeze.get(k, np.nan) for t, k in zip(df.ts, df.key)]
        return df

    casts, kills, loads = on_map(D["casts"]), on_map(D["kills"]), on_map(D["loadouts"])
    img, ext = ghost_image(derived, map_name)

    def base(ax):
        ax.imshow(img, extent=ext, origin="upper", zorder=0)
        if zones:
            zones.draw(ax)
        ax.set_xlim(ext[0], ext[1]); ax.set_ylim(ext[2], ext[3]); ax.set_xticks([]); ax.set_yticks([])

    dr = R[R.defender_team.isin(ids)]
    n_def, n_maps = len(dr), dr.game_id.nunique()
    def_keys = set(zip(dr.game_id, dr["round"]))
    lines = [f"# Scouting: {team_name} on {map_name.capitalize()}", "",
             f"Sample: **{n_maps} maps, {n_def} defense rounds**." +
             ("" if zones else " No zones file yet: spots are 4 m grid cells, not callouts."), ""]

    # ---------------- Sentinel setup utility
    sc = casts[casts.team_id.isin(ids) & (casts.side == "defender") & casts.ability.isin(SENTINEL_SETUP)
               & casts.key.isin(def_keys)].copy()
    sc = sc[sc.t_rel.isna() | (sc.t_rel <= SETUP_WINDOW)]
    sc["px"], sc["py"] = sc.sx.fillna(sc.x), sc.sy.fillna(sc.y)
    sc["util"] = sc.ability.map(SENTINEL_SETUP)
    lines += [f"## Sentinel setup utility (placed before {SETUP_WINDOW} s into the round)", ""]
    if zones:
        sc["zone"] = zones.label(sc.px, sc.py, {"callout", "other"})
        sc["zone"] = sc["zone"].fillna(OUTSIDE)
        tab = (sc.groupby(["zone", "util"])
                 .agg(rounds=("key", "nunique"), players=("player", lambda s: ", ".join(s.value_counts().index[:2])))
                 .reset_index().sort_values("rounds", ascending=False))
        tab = pd.concat([tab[tab.zone != OUTSIDE], tab[tab.zone == OUTSIDE]])
        lines += ["| Zone | Utility | Defense rounds | Player |", "|---|---|---|---|"]
        for _, r in tab.head(15).iterrows():
            lines.append(f"| {r.zone} | {r.util} | {r.rounds}/{n_def} ({pct(r.rounds, n_def)}) | {r.players} |")
    else:
        sc["cell"] = list(zip((sc.px // CELL).astype(int), (sc.py // CELL).astype(int)))
        rows = []
        for util, grp in sc.groupby("util"):
            cells = grp.groupby("cell").key.apply(set)
            for c in cells.index:
                near = set().union(*[cells.get((c[0] + dx, c[1] + dy), set()) for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
                sel = grp[[abs(a - c[0]) <= 1 and abs(b - c[1]) <= 1 for a, b in grp.cell]]
                rows.append(dict(util=util, rounds=len(near), cx=sel.px.mean(), cy=sel.py.mean(),
                                 players=", ".join(sel.player.value_counts().index[:2])))
        picked = []
        for z in sorted(rows, key=lambda r: -r["rounds"]):
            if all(z["util"] != p["util"] or np.hypot(z["cx"] - p["cx"], z["cy"] - p["cy"]) > 2.5 * CELL for p in picked):
                picked.append(z)
            if len(picked) == 8:
                break
        lines += ["| # | Utility | Defense rounds | Player |", "|---|---|---|---|"]
        for j, z in enumerate(picked, 1):
            lines.append(f"| {j} | {z['util']} | {z['rounds']}/{n_def} ({pct(z['rounds'], n_def)}) | {z['players']} |")
    lines.append("")

    fig, ax = plt.subplots(figsize=(9, 9)); base(ax)
    pal = plt.get_cmap("tab10")
    for i, (util, grp) in enumerate(sc.groupby("util")):
        ax.scatter(grp.px, grp.py, s=26, color=pal(i % 10), edgecolor="black", lw=.4, zorder=3,
                   label=f"{util} ({grp.key.nunique()} rounds)")
    if not zones:
        for j, z in enumerate(picked, 1):
            ax.annotate(str(j), (z["cx"], z["cy"]), fontsize=12, weight="bold", ha="center", va="center", zorder=5,
                        bbox=dict(boxstyle="circle", fc="white", ec="black"))
    ax.legend(loc="lower left", fontsize=8, framealpha=.9)
    ax.set_title(f"{team_name} – {map_name.capitalize()} – Sentinel setups on defense ({n_def} rounds)")
    fig.tight_layout(); fig.savefig(os.path.join(out, f"sentinel_{map_name}.png"), dpi=130); plt.close(fig)

    # ---------------- Operator
    lo = loads[loads.team_id.isin(ids)]
    op = lo[lo.primary == "operator"]
    lines += ["## Operator", ""]
    for side, label in (("defender", "Defense"), ("attacker", "Attack")):
        n_side = lo[lo.side == side].key.nunique()
        n_op = op[op.side == side].key.nunique()
        who = op[op.side == side].player.value_counts()
        lines.append(f"- **{label}:** Op bought or kept in {n_op}/{n_side} rounds ({pct(n_op, n_side)}). "
                     f"Holders: {', '.join(f'{p} {n}' for p, n in who.items()) or 'none'}.")
    # possession shifts: in how many maps did more than one player hold the Op on defense?
    opd = op[op.side == "defender"]
    if len(opd):
        per_map = opd.groupby("game_id").player.nunique()
        lines.append(f"- **Possession shifts:** on defense, the Op changed hands within the same map in "
                     f"{(per_map > 1).sum()}/{len(per_map)} maps where they used it.")

    ok = kills[kills.team_id.isin(ids) & (kills.weapon == "operator")]
    okd = ok[ok.side == "defender"].copy()
    # where Op holders die on defense (anti-strat: where to catch them)
    op_keys = set(zip(opd.key, opd.player_id))
    deaths = kills[[(k, v) in op_keys for k, v in zip(kills.key, kills.victim_id)]].copy()
    if len(ok):
        lines += [f"- **Op kills:** {len(ok)} total ({len(okd)} on defense); "
                  f"{pct(ok.first_kill.sum(), len(ok))} are the first kill of the round.",
                  f"- **Defense timing:** median {okd.t_rel.median():.0f} s into the round; "
                  f"{(okd.t_rel <= 20).sum()}/{len(okd)} kills in the first 20 s.",
                  f"- **Op holder deaths on defense:** {len(deaths)} (in {pct(len(deaths), len(opd))} of their Op rounds).", ""]
        if zones and len(okd):
            okd["angle"] = zones.label(okd.x, okd.y, {"op-aggressive", "op-passive"})
            okd["zone"] = zones.label(okd.x, okd.y, {"callout", "other"})
            kind = {z["name"]: z["kind"] for z in zones.zones}
            zstyle = {z["name"]: z.get("op_style") for z in zones.zones}
            # a drawn Op angle wins; otherwise the style of the callout the sniper stood in
            okd["style"] = (okd.angle.map(kind).map({"op-aggressive": "aggressive", "op-passive": "passive"})
                            .fillna(okd.zone.map(zstyle)).fillna("unlabelled"))
            lines += ["### Op kills on defense by angle", "", "| Angle / zone | Style | Kills | First kills | Median time |",
                      "|---|---|---|---|---|"]
            okd["where"] = okd.angle.fillna(okd.zone).fillna(OUTSIDE)
            for (where, style), g in okd.groupby(["where", "style"]):
                lines.append(f"| {where} | {style} | {len(g)} | {g.first_kill.sum()} | {g.t_rel.median():.0f} s |")
            if len(deaths):
                deaths["zone"] = zones.label(deaths.vx, deaths.vy, {"callout", "other"})
                dz = deaths.zone.fillna(OUTSIDE).value_counts()
                lines += ["", "Where the Op holder dies on defense: " +
                          ", ".join(f"{z} {n}" for z, n in dz.items()) + "."]
            agg = (okd["style"] == "aggressive").sum()
            lines += ["", f"Aggressive angles: **{agg}/{len(okd)} Op kills on defense ({pct(agg, len(okd))})**.", ""]
        fig, ax = plt.subplots(figsize=(9, 9)); base(ax)
        for x, y, vx, vy in zip(okd.x, okd.y, okd.vx, okd.vy):
            ax.plot([x, vx], [y, vy], color="#ff7b72", alpha=.4, lw=1, zorder=2)
        s = ax.scatter(okd.x, okd.y, c=okd.t_rel.clip(0, 60), cmap="viridis_r", s=45, edgecolor="black",
                       lw=.4, zorder=3, vmin=0, vmax=60)
        ax.scatter(okd.vx, okd.vy, marker="x", color="#ff7b72", s=25, zorder=3, label="victim")
        if len(deaths):
            ax.scatter(deaths.vx, deaths.vy, marker="v", color="white", edgecolor="black", s=40, zorder=3,
                       label=f"Op holder died ({len(deaths)})")
        ax.legend(loc="lower left", fontsize=8, framealpha=.9)
        fig.colorbar(s, ax=ax, shrink=.7, label="seconds into the round")
        ax.set_title(f"{team_name} – {map_name.capitalize()} – Op kills on defense ({len(okd)})\n"
                     "circle = sniper, x = victim")
        fig.tight_layout(); fig.savefig(os.path.join(out, f"operator_{map_name}.png"), dpi=130); plt.close(fig)
    else:
        lines += ["- No Op kills in this sample.", ""]

    open(os.path.join(out, f"report_{map_name}.md"), "w", encoding="utf-8").write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
