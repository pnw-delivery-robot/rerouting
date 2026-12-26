"""The two pictures in docs/, from the map and results/final.json.   python -m experiments.pictures   (needs matplotlib)"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                # noqa: E402

from experiments.run import GRAPH, MAIN, ROOT, main_route, part  # noqa: E402
from rerouting.campus import Campus                            # noqa: E402

BLUE, ORANGE, GREEN, YELLOW, INK, GREY, LINE = "#257de0", "#f47230", "#00b894", "#f2a600", "#191919", "#666666", "#c2c2c2"
plt.rcParams.update({"font.size": 11, "text.color": INK, "axes.labelcolor": GREY, "xtick.color": GREY, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.edgecolor": LINE})


def routes():
    c = Campus(GRAPH)
    main = main_route(c, *MAIN)
    busy = part(c, main, 0.5, 0.88)
    way = c.route(*MAIN, lambda i, _: None if c.walk[i] in busy else c.metres(i))[0]
    fig, ax = plt.subplots(figsize=(7, 7.6))
    for i in set(c.walk.values()):
        ax.plot(*zip(*c.links[i][3]), color="#d9d9d9", lw=1.2, zorder=1)
    for route, color, z, w in ((way, ORANGE, 2, 6), (main, BLUE, 3, 3)):
        for i in route:
            ax.plot(*zip(*c.links[i][3]), color=color, lw=w, zorder=z, solid_capstyle="round")
    pts = [p for i in main + way for p in c.links[i][3]]
    x0, x1, y0, y1 = min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)
    ax.set(xlim=(x0 - 45, x1 + 70), ylim=(y0 - 30, y1 + 30), xticks=[], yticks=[])
    ax.set_aspect("equal")
    for s in ax.spines.values():
        s.set_visible(False)
    for n, name in zip(MAIN, ("SULB", "Calumet Hall")):
        x, y = c.nodes[n]
        ax.plot(x, y, "o", color=INK, ms=8, zorder=5)
        ax.annotate(name, (x, y), xytext=(10, 6), textcoords="offset points", weight="bold", zorder=6)
    m, w = (sum(map(c.metres, r)) for r in (main, way))
    ax.plot([], [], color=BLUE, lw=3, label=f"shortest: {m:.0f} m")
    ax.plot([], [], color=ORANGE, lw=6, label=f"way round, when the south part is busy: {w:.0f} m")
    ax.legend(loc="lower left", frameon=False, bbox_to_anchor=(-0.05, 1.0))
    fig.text(0.02, 0.01, f"Map: campus-delivery-robot, graph {c.version}. © OpenStreetMap contributors, ODbL.", size=8, color=GREY)
    fig.savefig(ROOT / "docs/routes.png", dpi=150, bbox_inches="tight", facecolor="white")


def savings():
    d = json.loads((ROOT / "results/final.json").read_text())
    cases = [n for n in d if n not in ("blocked path", "no way round") and not n.startswith("one freak")]
    cases.sort(key=lambda n: d[n]["saved_vs_fixed"]["ours"][0])
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.axvline(0, color=INK, lw=1)
    ax.grid(axis="x", color="#e7e7e7", lw=0.8)
    ax.set_axisbelow(True)
    for y, n in enumerate(cases):
        s = d[n]["saved_vs_fixed"]
        for key, color, off, mark in (("best", GREEN, 0.27, "D"), ("poster+speed", ORANGE, 0.09, "s"),
                                      ("live", YELLOW, -0.09, "^"), ("ours", BLUE, -0.27, "o")):
            v, lo, hi = s[key]
            if key == "ours":
                ax.plot([lo, hi], [y + off] * 2, color=color, lw=2, zorder=2)
            ax.plot(v, y + off, mark, color=color, ms=8, mec="white", mew=1, zorder=3)
    names = {"heavy, south half": "heavy crowd", "heavy, north half": "heavy crowd, other places"}     # places are random here
    ax.set_yticks(range(len(cases)), [names.get(n, n) for n in cases])
    ax.tick_params(length=0)
    ax.set_xlabel("seconds saved per trip, against always taking the shortest walk (a trip is 11 to 14 minutes)")
    for color, mark, name in ((BLUE, "o", "this code, with its 95 % range"), (YELLOW, "^", "looking ahead only, no memory"),
                              (ORANGE, "s", "poster, at the cart's real speed"),
                              (GREEN, "D", "best possible, knowing every crowd in advance")):
        ax.plot([], [], mark, color=color, ms=8, label=name)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), frameon=False, ncols=1)
    fig.text(0.01, -0.02, "Simulation only, invented crowds, other places than the code was tuned on. Not shown: the poster as printed\n"
             "(about 20 s lost), blocked walks, freak delays. All numbers: results/final.csv.", size=8, color=GREY)
    fig.savefig(ROOT / "docs/savings.png", dpi=150, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    routes()
    savings()
