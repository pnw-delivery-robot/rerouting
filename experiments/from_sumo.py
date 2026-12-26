"""SUMO's floating-car output -> the people file of sumo/README.md.

    sumo -c campus.sumocfg --fcd-output monday_1.fcd.xml
    python -m experiments.from_sumo --weekday 0 --run 1 --begin 420 monday_1.fcd.xml >> people.csv

--begin: the minute of the day at SUMO's time 0. The network's coordinates must be the campus map's metres; if netconvert
moved them, pass its netOffset (first line of the .net.xml) as --offset x y.
"""
import argparse
import csv
import math
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

from rerouting import robot
from rerouting.campus import Campus
from experiments.people import COLUMNS

NEAR_M = 4.0                                                  # a person further than this from every walk is not on one


def nearest(campus, x, y):
    best, gap = None, NEAR_M
    for i in sorted(set(campus.walk.values())):
        pts = campus.links[i][3]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            n2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1e-9
            u = min(max(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / n2, 0), 1)
            d = math.hypot(x - ax - u * (bx - ax), y - ay - u * (by - ay))
            if d < gap:
                best, gap = i, d
    return best


def count(campus, fcd, minutes=5, offset=(0.0, 0.0)):
    """-> {(walk, slot): mean number of people on it}, slots counted from SUMO's time 0"""
    people, steps, where = defaultdict(int), defaultdict(int), {}
    for _, el in ET.iterparse(fcd):
        if el.tag != "timestep":
            continue
        slot = int(float(el.get("time")) // (60 * minutes))
        steps[slot] += 1
        for p in el.findall("person"):
            at = round(float(p.get("x")) - offset[0]), round(float(p.get("y")) - offset[1])
            if at not in where:
                where[at] = nearest(campus, *at)
            if where[at] is not None:
                people[where[at], slot] += 1
        el.clear()
    return {(w, s): n / steps[s] for (w, s), n in people.items()}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("fcd")
    a.add_argument("--graph", default=robot.graph())
    a.add_argument("--weekday", type=int, required=True, help="0 is Monday")
    a.add_argument("--run", type=int, required=True, help="1, 2, 3 ...: one per random seed")
    a.add_argument("--begin", type=float, required=True, help="minute of the day at SUMO's time 0")
    a.add_argument("--minutes", type=int, default=5)
    a.add_argument("--width", type=float, default=2.0, help="metres of walk people can use")
    a.add_argument("--offset", type=float, nargs=2, default=(0.0, 0.0))
    a.add_argument("--header", action="store_true", help="write the column names first")
    a = a.parse_args()
    campus, out = Campus(a.graph), csv.writer(sys.stdout)
    if a.header:
        out.writerow([*COLUMNS, "metres"])
    for (w, s), n in sorted(count(campus, a.fcd, a.minutes, a.offset).items(), key=lambda x: (x[0][1], x[0][0])):
        (x1, y1), (x2, y2) = campus.ends(w)
        m = a.begin + s * a.minutes
        out.writerow([a.weekday, a.run, m, m + a.minutes, x1, y1, x2, y2, round(n, 2), a.width, round(campus.metres(w), 1)])


if __name__ == "__main__":
    main()
