"""How slow must the crowd be before learning pays, and what does simply leaving later do?   python -m experiments.sweep"""
import json
import statistics as st
from concurrent.futures import ProcessPoolExecutor

from experiments.run import GRAPH, MAIN, ROOT, interval, main_route, make, nearby, part
from experiments.world import GROUP, PNW, World
from rerouting import robot
from rerouting.campus import Campus
from rerouting.settings import load

SPEEDS = [0.9, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2]


def _changing(day, minute):
    return any(s - 15 <= minute < s for s in PNW.get(GROUP.get(day % 7), ()))


def one(job):
    slow, seed, speed = job
    c = nearby(Campus(GRAPH), *MAIN)
    route = main_route(c, *MAIN)
    w = World(c, *MAIN, f"sweep/{seed}", speed, crowd=part(c, route, 0.5, 0.88), slow_to=slow)
    past, later = w.trips(0, 300), w.trips(300, 150)
    out = {}
    for p in ("fixed", "live", "ours", "rule"):
        policy, learn = make(p, w, load(speed_mps=speed))
        for t in past if learn else ():
            w.drive(t, policy, learn)
        out[p] = st.mean(w.drive(t, policy, learn)[0] for t in later)
    # fixed route, but wait at the door until the timetable says the walk will be clear (looked up every minute, 15 at most)
    at = {}
    x = 0.0
    for i in route:
        at[i], x = x, x + c.metres(i) / speed / 60
    crowded = [i for i in route if c.walk[i] in w.crowd]
    clear = lambda t, d: not any(_changing(t.day, t.minute + d + at[i] + k) for i in crowded
                                 for k in (0, c.metres(i) / speed / 60))
    waits = [next((d for d in range(16) if clear(t, d)), 0) for t in later]
    policy, _ = make("fixed", w, load(speed_mps=speed))
    out["leave_later"] = st.mean(w.drive(t, policy, None, d)[0] for t, d in zip(later, waits))
    out["waited_min"] = st.mean([d for d in waits if d] or [0])
    out["share_waiting"] = st.mean(d > 0 for d in waits)
    return out


def main():
    print(f"SIMULATION ONLY. Map {Campus(GRAPH).version}, cart speed {robot.service_speed()} m/s")
    jobs = [(v, k, robot.service_speed()) for v in SPEEDS for k in range(12)]
    with ProcessPoolExecutor() as ex:
        runs = list(ex.map(one, jobs))
    table = []
    for v in SPEEDS:
        r = [x for (s, *_), x in zip(jobs, runs) if s == v]
        row = {"crowd_speed_share": v, "fixed_s": round(st.mean(x["fixed"] for x in r), 1)}
        for p in ("live", "ours", "rule", "leave_later"):
            row[p] = [round(z, 1) for z in interval([x["fixed"] - x[p] for x in r])]
        row["waited_min"], row["share_waiting"] = round(st.mean(x["waited_min"] for x in r), 1), round(st.mean(x["share_waiting"] for x in r), 2)
        table.append(row)
        print(row)
    (ROOT / "runs").mkdir(exist_ok=True)
    (ROOT / "runs/sweep.json").write_text(json.dumps(table, indent=1))


if __name__ == "__main__":
    main()
