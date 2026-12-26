"""One command, fixed seeds, every policy on the same trips:   python -m experiments.run [dev|final] [--seeds N]
    python -m experiments.run people --file crowd.csv        counted or SUMO people instead of the invented crowd
Writes results/<set>.json and .csv and prints the pass lines (written down before the first run: PASS_LINES.md)."""
import argparse
import csv
import json
import math
import os
import random
import statistics as st
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from experiments.world import GIVE_UP, OTHER, PNW, World
from rerouting.campus import Campus
from rerouting.history import History
from rerouting.poster import Poster
from rerouting.router import Router
from rerouting.settings import load
from experiments.people import Counted

ROOT = Path(__file__).resolve().parents[1]
GRAPH = Path(os.environ.get("CAMPUS_GRAPH", ROOT / "data/pnw_hammond.geojson"))      # swap the map here
MAIN = tuple(Campus(GRAPH).place[n] for n in ("SULB", "Calumet Hall"))    # by name: the map gets renumbered


# --- policies ------------------------------------------------------------------------------------------------
class Fixed(Router):
    """The shortest walk, whatever happens. It waits out every blockage."""
    def __init__(self, c, s):
        super().__init__(c, None, s)

    def start(self, a, b, day, minute):
        self.goal, self.seen = b, {}
        self.plan, _ = self.c.route(a, b, lambda i, _: self.plain(i))
        return self.plan

    def at_junction(self, node, *_):
        if self.plan and self.c.links[self.plan[0]][0] != node:
            self.plan = self.plan[1:]
        return self.plan

    def stalled(self, *_):
        return None


class Rule:
    """A person wrote down: these walks are slow at class change, by about this much."""
    def __init__(self, world, s):
        self.w, self.s = world, s

    def extra(self, walk, day, minute):
        if walk not in self.w.crowd or not self.s.class_change(day % 7, minute):
            return 0.0
        return self.w.c.metres(walk) / s_speed(self.s) * (1 / self.w.slow_to - 1)


def s_speed(s):
    return s.speed_mps


def make(name, world, settings):
    """-> (policy, learn function or None)"""
    c = world.c
    if name == "fixed":
        return Fixed(c, settings), None
    if name == "live":
        s = load(use_history=False)
        return Router(c, None, s), None
    if name == "rule":
        return Router(c, Rule(world, settings), settings), None
    if name == "poster":
        p = Poster(c)
        return p, lambda link, day, minute, actual, seen: p.learn(link, minute, actual)
    if name == "poster_0.8":                                  # the poster with only its speed corrected
        p = Poster(c, v_nominal=0.8)
        return p, lambda link, day, minute, actual, seen: p.learn(link, minute, actual)
    h = History(settings)

    def learn(link, day, minute, actual, seen):
        h.learn(c.walk[link], day, minute, actual - c.metres(link) / settings.speed_mps)
        for i, x in seen.items():                             # crowds it saw but did not enter still teach
            if c.walk[i] != c.walk[link]:
                h.learn(c.walk[i], day, minute, x, 0.5)
    return Router(c, h, settings), learn


POLICIES = ["fixed", "live", "poster", "poster_0.8", "ours", "rule"]


# --- places --------------------------------------------------------------------------------------------------
def nearby(campus, start, goal, stretch=2.2):
    """Only the walks that any sane route could use, so the runs are quick. Same routes, checked by a test."""
    from_start, to_goal = _dist(campus, start, False), _dist(campus, goal, True)
    best = from_start[goal]
    keep = {n for n in campus.nodes if from_start.get(n, 1e9) + to_goal.get(n, 1e9) <= stretch * best}
    c = Campus.__new__(Campus)
    c.nodes, c.name = campus.nodes, campus.name
    c.links = {i: l for i, l in campus.links.items() if l[0] in keep and l[1] in keep}
    c.out = {n: [i for i in campus.out[n] if i in c.links] for n in campus.nodes}
    c.twin, c.walk = campus.twin, campus.walk
    return c


def _dist(campus, source, reverse):
    import heapq
    adj = {}
    for a, b, m, _ in campus.links.values():
        adj.setdefault(b if reverse else a, []).append((a if reverse else b, m))
    d, heap = {source: 0.0}, [(0.0, source)]
    while heap:
        x, n = heapq.heappop(heap)
        if x > d[n]:
            continue
        for m, w in adj.get(n, []):
            if x + w < d.get(m, 1e18):
                d[m] = x + w
                heapq.heappush(heap, (x + w, m))
    return d


def main_route(c, a, b):
    r, _ = c.route(a, b, lambda i, _: c.metres(i))
    return r


def part(c, route, lo, hi):
    """Walks whose middle lies between two shares of the route's length."""
    total, at, out = sum(map(c.metres, route)), 0.0, []
    for i in route:
        mid = (at + c.metres(i) / 2) / total
        at += c.metres(i)
        if lo <= mid <= hi:
            out.append(c.walk[i])
    return out


def scenarios(which, people=None):
    """name -> dict(place, how many trips to learn from, how many to score, world options)"""
    if which == "people":
        return {"people from the file": dict(place=MAIN, history=400, score=200, crowd=None, slow_to=1.0, people=people)}
    south, north = (0.5, 0.88), (0.08, 0.32)                  # shares of the main route
    base = dict(place=MAIN, history=400, score=200, crowd=None, slow_to=1.0)
    s = {
        "no crowds": dict(base),
        "mild crowds": dict(base, crowd=(0.0, 1.0), slow_to=0.9),
        "heavy, south half": dict(base, crowd=south, slow_to=0.4),
        "heavy, north half": dict(base, crowd=north, slow_to=0.4),
        "medium, south half": dict(base, crowd=south, slow_to=0.6),
        "few trips": dict(base, crowd=south, slow_to=0.4, history=0, score=30),
        "1500 trips": dict(base, crowd=south, slow_to=0.4, history=1500),
        "new semester": dict(base, crowd=south, slow_to=0.4, score=50, new_term=True),
        "wrong timetable": dict(base, crowd=south, slow_to=0.4, score=100, wrong_times=True),
        "no timetable": dict(base, crowd=south, slow_to=0.4, no_times=True),
        # added after the judges: the crowd's timing no longer matches anything the code assumes
        "crowd starts late": dict(base, crowd=south, slow_to=0.4, pulse=(-10, 5)),
        "crowd after class starts": dict(base, crowd=south, slow_to=0.4, pulse=(0, 15)),
        "crowd sizes of their own": dict(base, crowd=south, slow_to=0.4, own_sizes=True),     # added in round 3
        "crowd on the way round too": dict(base, crowd="both", slow_to=0.4),
        "crowd disappears": dict(base, crowd=south, slow_to=0.4, score=100, stops=True),
        "two trips a week": dict(base, crowd=south, slow_to=0.4, history=30, score=30, per_day=0.4),
        "one freak delay": dict(base, history=1, score=100, freak=True, events=0.0),
        "one freak delay, cheap way round": dict(base, history=1, score=100, freak="cheap", events=0.0),
        "blocked path": dict(base, history=0, score=60, blocks=(0.08, 0.88)),
        "no way round": dict(base, history=0, score=30, blocks=(0.0, 0.05), events=0.0),
    }
    if which in ("heldout", "final"):
        s = {k: v for k, v in s.items() if k not in ("medium, south half", "1500 trips")}
    return s


# --- one seed of one scenario ----------------------------------------------------------------------------------
def one(job):
    which, name, sc, seed = job
    campus = Campus(GRAPH)
    rnd = random.Random(f"{which}/{name}/{seed}")
    a, b = sc["place"]
    if which in ("heldout", "final"):                                    # other places: any trip of 200 to 600 m
        while True:
            a, b = rnd.sample(sorted(campus.nodes), 2)
            r = main_route(campus, a, b)
            if r and 200 <= sum(map(campus.metres, r)) <= 600 and len(r) >= 5:
                break
    c = nearby(campus, a, b)
    route = main_route(c, a, b)
    span = sc["crowd"]
    if which in ("heldout", "final") and span and span not in ("both", (0.0, 1.0)):
        lo = rnd.uniform(0.05, 0.55)
        span = (lo, lo + rnd.uniform(0.25, 0.4))
    crowd = part(c, route, *span) if span and span != "both" else []
    if span == "both":
        crowd = part(c, route, 0.5, 0.88)
        other, _ = c.route(a, b, lambda i, _: None if c.walk[i] in crowd else c.metres(i))
        crowd += [c.walk[i] for i in other or [] if i not in route]
    blocks = part(c, route, *sc["blocks"]) if sc.get("blocks") else None
    if sc.get("blocks") and name == "no way round":
        blocks = [c.walk[route[0]]]
        if c.route(a, b, lambda i, _: None if c.walk[i] in blocks else c.metres(i))[0]:
            return None                                       # this place has a way round: not this scenario
    if sc.get("blocks") and name == "blocked path":
        blocks = [w for w in blocks if c.route(a, b, lambda i, _: None if c.walk[i] == w else c.metres(i))[0]]
        if not blocks:
            return None
    people = Counted(c, sc["people"]) if sc.get("people") else None
    kw = dict(crowd=crowd, slow_to=sc["slow_to"], events=sc.get("events", 0.05), blocks=blocks,
              pulse=sc.get("pulse", (-15, 0)), people=people,
              own_sizes=sc.get("own_sizes", False))
    w = World(c, a, b, f"{which}/{seed}", bell=OTHER if sc.get("new_term") else PNW, **kw)
    rate = sc.get("per_day", 5)
    past = w.trips(0, sc["history"], rate)
    if sc.get("stops"):
        w.stops_after = w.trips(sc["history"], 1, rate)[0].day
    if sc.get("freak"):
        longest = max(part(c, route, 0.1, 0.9), key=c.metres)
        if sc["freak"] == "cheap":                            # added in round 2, from the skeptic's case 11
            longest = min(part(c, route, 0.1, 0.9), key=lambda k: c.route(a, b, lambda i, _: None if c.walk[i] == k
                                                                          else c.metres(i))[1])
        past[0].event = (longest, 0.5, 300.0)
        for t in past:
            t.minute = 780.0
    later = w.trips(sc["history"], sc["score"], rate)
    w2 = w
    if sc.get("new_term"):
        w2 = World(c, a, b, f"{which}/{seed}", bell=PNW, **kw)
    out = {"best": [min(w2.hindsight(t), GIVE_UP) for t in later]}
    for p in POLICIES:
        settings = load()                                     # config/class_times.yaml: the real times
        if sc.get("wrong_times"):
            settings.starts = OTHER                           # the hand-written rule gets the same wrong timetable
        if sc.get("no_times"):
            settings.starts = {}
        if sc.get("new_term"):
            settings.starts = OTHER                           # last term's times, until the trips that count start
        policy, learn = make(p, w2 if p == "rule" else w, settings)
        if learn:
            for t in past:
                w.drive(t, policy, learn)
        if sc.get("new_term"):
            if hasattr(policy, "s"):                          # the team swaps the timetable file at the new term
                policy.s.starts = PNW
                if getattr(policy, "h", None) is not None:
                    policy.h.s.starts = PNW
        rows = [w2.drive(t, policy, learn) for t in later]
        out[p] = [round(r[0], 1) for r in rows]
        out[p + "/changes"] = [r[2] for r in rows]
        out[p + "/repeat"] = [max(_count(r[1])) for r in rows]
    out["hit"] = [any(w2.crowd_extra(i, t.day, t.minute + k) > 5 for i in route for k in (0, 3, 6)) for t in later]
    out["plain"] = sum(map(c.metres, route)) / 0.8
    return out


def _count(links):
    from collections import Counter
    return Counter(links).values()


# --- scoring ---------------------------------------------------------------------------------------------------
def interval(x):
    """Mean and 95 % interval over seeds (seeds are the independent units, not trips)."""
    m = st.mean(x)
    if len(x) < 2:
        return m, m, m
    t = {8: 2.36, 10: 2.26, 12: 2.20, 20: 2.09}.get(len(x), 2.4)
    half = t * st.stdev(x) / math.sqrt(len(x))
    return m, m - half, m + half


def saved(runs, a, b):
    """Seconds per trip that policy a saves over policy b."""
    return interval([st.mean(y - x for x, y in zip(r[a], r[b])) for r in runs])


def judge(name, runs, who="ours"):
    """-> [(pass line, ok, what happened)]"""
    m, lo, hi = saved(runs, who, "fixed")
    v, vlo, vhi = saved(runs, who, "live")
    say = f"{m:+.1f} s a trip against fixed ({lo:+.1f} to {hi:+.1f})"
    limit = {"no crowds": 1, "mild crowds": 2, "few trips": 2, "new semester": 5, "wrong timetable": 3,
             "crowd on the way round too": 3, "crowd disappears": 5,
             "two trips a week": 3, "one freak delay": 3, "one freak delay, cheap way round": 3}.get(name)
    out = []
    if limit is not None:
        out.append((f"loses at most {limit} s a trip", m >= -limit, say))
    if name.startswith("heavy") or name in ("1500 trips", "no timetable", "crowd starts late", "crowd after class starts",
                                             "crowd sizes of their own"):
        out.append(("saves time", lo > 0, say))
        out.append(("history beats live-only", vlo > 0, f"{v:+.1f} s a trip against live-only ({vlo:+.1f} to {vhi:+.1f})"))
    if name == "blocked path":
        t = [(x, h, r["plain"]) for r in runs for x, h in zip(r[who], r["best"])]
        out.append(("always arrives", all(x < GIVE_UP for x, _, _ in t), f"{sum(x >= GIVE_UP for x, _, _ in t)} of {len(t)} never arrived"))
        worst = max(x - (2 * h + 30) for x, h, _ in t)
        out.append(("at most twice the best plus 30 s", worst <= 0, f"worst case {worst:+.0f} s from that limit"))
    if name == "no way round":
        same = all(r[who + "/changes"] == [0] * len(r[who]) for r in runs)
        out.append(("never turns back", same, "no route changes" if same else "it turned back"))
    if name == "people from the file":                        # no pass line: it reports, it does not judge
        out.append(("a clear gain (not a pass line, a finding)", lo > 0, say))
    ch = [x for r in runs for x in r[who + "/changes"]]
    rep = max(x for r in runs for x in r[who + "/repeat"])
    if name != "blocked path":
        out.append(("no flapping", sum(x <= 2 for x in ch) >= 0.99 * len(ch) and rep < 3, f"most changes {max(ch)}, same stretch at most {rep} times"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which", nargs="?", default="dev", choices=["dev", "heldout", "final", "people"])
    ap.add_argument("--file", help="people on the walks: see sumo/README.md")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--only")
    a = ap.parse_args()
    first = {"dev": 100, "heldout": 9000, "final": 9700, "people": 100}[a.which]
    todo = [(a.which, n, sc, first + k) for n, sc in scenarios(a.which, a.file).items() if not a.only or a.only in n
            for k in range(a.seeds)]
    with ProcessPoolExecutor() as ex:
        done = list(ex.map(one, todo))
    table, fails = {}, 0
    for name in dict.fromkeys(t[1] for t in todo):
        runs = [d for t, d in zip(todo, done) if t[1] == name and d]
        if not runs:
            print(f"\n== {name}: no place fits")
            continue
        row = {p: [round(x, 1) for x in saved(runs, p, "fixed")] for p in POLICIES[1:] + ["best"]}
        table[name] = dict(saved_vs_fixed=row, fixed_mean=round(st.mean(st.mean(r["fixed"]) for r in runs), 1),
                           seeds=len(runs), live_vs_ours=[round(x, 1) for x in saved(runs, "ours", "live")],
                           never_arrived={p: sum(x >= GIVE_UP for r in runs for x in r[p]) for p in POLICIES},
                           hit_share=round(st.mean(st.mean(r["hit"]) for r in runs), 2), checks=[])
        hit = [st.mean(f - o for f, o, h in zip(r["fixed"], r["ours"], r["hit"]) if h) for r in runs if any(r["hit"])]
        table[name]["ours_saves_on_crowded_trips"] = round(st.mean(hit), 1) if hit else None
        print(f"\n== {name}: fixed route {table[name]['fixed_mean']} s a trip, {len(runs)} seeds, "
              f"{table[name]['hit_share']:.0%} of trips meet a crowd")
        for p, (m, lo, hi) in row.items():
            print(f"   {p:11s} saves {m:+7.1f} s  ({lo:+.1f} to {hi:+.1f})   never arrived: {table[name]['never_arrived'].get(p, 0)}")
        if hit:
            print(f"   on the trips that meet the crowd, ours saves {st.mean(hit):+.1f} s")
        for line, ok, what in judge(name, runs):
            fails += not ok
            table[name]["checks"].append([line, bool(ok), what])
            print(f"   {'PASS' if ok else 'FAIL'}  {line}: {what}")
        for line, ok, what in judge(name, runs, "poster"):
            table[name].setdefault("poster_checks", []).append([line, bool(ok), what])
    (ROOT / "results").mkdir(exist_ok=True)
    if not a.only:
        (ROOT / f"results/{a.which}.json").write_text(json.dumps(table, indent=1))
        with open(ROOT / f"results/{a.which}.csv", "w", newline="") as f:
            out = csv.writer(f)
            out.writerow(["case", "way of choosing", "saved_s", "low", "high", "never_arrived", "fixed_route_s"])
            for n, r in table.items():
                for p, x in r["saved_vs_fixed"].items():
                    out.writerow([n, p, *x, r["never_arrived"].get(p, 0), r["fixed_mean"]])
    print(f"\n{fails} pass lines failed for our version")
    return fails


if __name__ == "__main__":
    raise SystemExit(1 if main() else 0)
