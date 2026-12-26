"""One command, fixed seeds, every policy on the same trips:   python -m experiments.run [dev|final] [--seeds N]
    python -m experiments.run dev --speed 0.8                another cart speed than the robot's own, to see if it matters
    python -m experiments.run people --file crowd.csv        counted or SUMO people instead of the invented crowd
Writes runs/<set>.json and .csv and prints the pass lines (written down before the first run: PASS_LINES.md)."""
import argparse
import csv
import json
import math
import random
import statistics as st
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from experiments.world import GIVE_UP, GROUP, OTHER, PNW, World
from rerouting import robot
from rerouting.campus import Campus
from rerouting.history import History
from rerouting.poster import Poster
from rerouting.router import Router
from rerouting.settings import load
from experiments.people import Counted

ROOT = Path(__file__).resolve().parents[1]
GRAPH = robot.graph()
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
    """A person wrote down: these walks are slow in the 15 minutes before a class starts, by about this much."""
    def __init__(self, world, s):
        self.w, self.s, self.speed = world, s, s.speed_mps

    def extra(self, walk, day, minute):
        if walk not in self.w.crowd or not any(s - 15 <= minute < s for s in PNW.get(GROUP.get(day % 7), ())):
            return 0.0
        return self.w.c.metres(walk) / self.speed * (1 / self.w.slow_to - 1)


def make(name, world, settings):
    """-> (policy, learn function or None)"""
    c = world.c
    if name == "fixed":
        return Fixed(c, settings), None
    if name == "live":
        return Router(c, None, load(use_history=False, speed_mps=settings.speed_mps)), None
    if name == "rule":
        return Router(c, Rule(world, settings), settings), None
    if name == "poster":
        p = Poster(c)
        return p, lambda link, day, minute, actual, *_: p.learn(link, minute, actual)
    if name == "poster+speed":                                # the poster with only its speed corrected
        p = Poster(c, v_nominal=settings.speed_mps)
        return p, lambda link, day, minute, actual, *_: p.learn(link, minute, actual)
    h = History(settings)

    def learn(link, day, minute, actual, waited, seen):       # what ros/rerouting_node.py does with a stretch
        if not waited and link not in seen:
            h.drove(c.metres(link), actual)
        h.learn(c.walk[link], day, minute, actual - c.metres(link) / h.speed)
    return Router(c, h, settings), learn


POLICIES = ["fixed", "live", "poster", "poster+speed", "ours", "rule"]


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
        "speed set 25 % too fast": dict(base, nominal=1.25),   # added in round 4: averaging does not fix a wrong speed
        "speed set 25 % too slow": dict(base, nominal=0.75),
        "speed set 25 % too fast, heavy": dict(base, crowd=south, slow_to=0.4, nominal=1.25),
        # added after three reviewers: the crowd's timing no longer matches anything the code assumes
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
    which, name, sc, seed, speed = job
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
    people = Counted(c, sc["people"], speed) if sc.get("people") else None
    kw = dict(crowd=crowd, slow_to=sc["slow_to"], events=sc.get("events", 0.05), blocks=blocks,
              pulse=sc.get("pulse", (-15, 0)), people=people,
              own_sizes=sc.get("own_sizes", False))
    w = World(c, a, b, f"{which}/{seed}", speed, bell=OTHER if sc.get("new_term") else PNW, **kw)
    rate = sc.get("per_day", 5)
    past = w.trips(0, sc["history"], rate)
    if sc.get("stops"):
        w.stops_after = w.trips(sc["history"], 1, rate)[0].day
    if sc.get("freak"):
        longest = max(part(c, route, 0.1, 0.9), key=c.metres)
        if sc["freak"] == "cheap":                            # added in round 2, from a reviewer's case
            longest = min(part(c, route, 0.1, 0.9), key=lambda k: c.route(a, b, lambda i, _: None if c.walk[i] == k
                                                                          else c.metres(i))[1])
        past[0].event = (longest, 0.5, 300.0)
        for t in past:
            t.minute = 780.0
    later = w.trips(sc["history"], sc["score"], rate)
    w2 = w
    if sc.get("new_term"):
        w2 = World(c, a, b, f"{which}/{seed}", speed, bell=PNW, **kw)
    out = {"best": [min(w2.hindsight(t), GIVE_UP) for t in later]}
    for p in POLICIES:
        settings = load(speed_mps=speed * sc.get("nominal", 1))
        policy, learn = make(p, w2 if p == "rule" else w, settings)
        if learn:
            for t in past:
                w.drive(t, policy, learn)
        rows = [w2.drive(t, policy, learn) for t in later]
        out[p] = [round(r[0], 1) for r in rows]
        out[p + "/changes"] = [r[2] for r in rows]
        out[p + "/repeat"] = [max(_count(r[1])) for r in rows]
    out["hit"] = [_meets(w2, route, t) for t in later]
    out["plain"] = sum(map(c.metres, route)) / speed
    return out


def _meets(w, route, trip):
    """Would the shortest walk run into the crowd? With the times at which the cart would really be on each walk."""
    t = 0.0
    for i in route:
        x = w.crowd_extra(i, trip.day, trip.minute + t / 60)
        if x > 5:
            return True
        t += w.c.metres(i) / w.speed + x
    return False


def _count(links):
    from collections import Counter
    return Counter(links).values()


# --- scoring ---------------------------------------------------------------------------------------------------
T95 = [12.71, 4.30, 3.18, 2.78, 2.57, 2.45, 2.36, 2.31, 2.26, 2.23, 2.20, 2.18, 2.16, 2.14, 2.13, 2.12, 2.11, 2.10, 2.09,
       2.09, 2.08, 2.07, 2.07, 2.06, 2.06, 2.06, 2.05, 2.05, 2.05, 2.04]                       # Student's t, 1 to 30


def interval(x):
    """Mean and 95 % interval over seeds (seeds are the independent units, not trips)."""
    m = st.mean(x)
    if len(x) < 2:
        return m, m, m
    t = T95[min(len(x) - 2, len(T95) - 1)]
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
    limit = {"no crowds": 1, "mild crowds": 2, "few trips": 2, "new semester": 5, "speed set 25 % too fast": 1, "speed set 25 % too slow": 1,
             "crowd on the way round too": 3, "crowd disappears": 5,
             "two trips a week": 3, "one freak delay": 3, "one freak delay, cheap way round": 3}.get(name)
    out = []
    if limit is not None:
        out.append((f"loses at most {limit} s a trip", m >= -limit, say))
    if name.startswith("heavy") or name in ("1500 trips", "speed set 25 % too fast, heavy", "crowd starts late", "crowd after class starts",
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
    ap.add_argument("--save", action="store_true", help="write to results/, which the docs quote, instead of runs/")
    ap.add_argument("--speed", type=float, help="m/s; default: the robot's own")
    a = ap.parse_args()
    speed, name_ = a.speed or robot.service_speed(), a.which + (f"_{a.speed}" if a.speed else "")
    print(f"SIMULATION ONLY. Map {Campus(GRAPH).version}, cart speed {speed} m/s, set: {name_}")
    first = {"dev": 100, "heldout": 9000, "final": 10100, "people": 100}[a.which]
    todo = [(a.which, n, sc, first + k, speed) for n, sc in scenarios(a.which, a.file).items() if not a.only or a.only in n
            for k in range(a.seeds)]
    with ProcessPoolExecutor() as ex:
        done = list(ex.map(one, todo))
    table, fails, new = {}, 0, 0
    old = ROOT / f"results/{name_}.json"
    known = {(n, c[0]) for n, r in json.loads(old.read_text()).items() for c in r["checks"] if not c[1]} if old.exists() else set()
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
            print(f"   {p:12s} saves {m:+7.1f} s  ({lo:+.1f} to {hi:+.1f})   never arrived: {table[name]['never_arrived'].get(p, 0)}")
        if hit:
            print(f"   on the trips that meet the crowd, ours saves {st.mean(hit):+.1f} s")
        for line, ok, what in judge(name, runs):
            fails += not ok
            new += not ok and (name, line) not in known
            table[name]["checks"].append([line, bool(ok), what])
            print(f"   {'PASS' if ok else 'FAIL (known, docs/results.md)' if (name, line) in known else 'FAIL'}  {line}: {what}")
        for line, ok, what in judge(name, runs, "poster"):
            table[name].setdefault("poster_checks", []).append([line, bool(ok), what])
    out_dir = ROOT / ("results" if a.save else "runs")         # results/ is what the docs quote: only on purpose
    out_dir.mkdir(exist_ok=True)
    if not a.only:
        (out_dir / f"{name_}.json").write_text(json.dumps(table, indent=1))
        with open(out_dir / f"{name_}.csv", "w", newline="") as f:
            out = csv.writer(f)
            out.writerow(["case", "way of choosing", "saved_s", "low", "high", "never_arrived", "fixed_route_s"])
            for n, r in table.items():
                for p, x in r["saved_vs_fixed"].items():
                    out.writerow([n, p, *x, r["never_arrived"].get(p, 0), r["fixed_mean"]])
    print(f"\n{fails} pass lines failed for this code, {new} of them not known before")
    return new


if __name__ == "__main__":
    raise SystemExit(1 if main() else 0)
