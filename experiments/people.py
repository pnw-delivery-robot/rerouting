"""People on the walks, from a file: SUMO's output or a count by hand. The format is in sumo/README.md."""
import csv
from collections import defaultdict

from rerouting.crowd import share_of_speed

COLUMNS = ("weekday", "run", "minute_from", "minute_to", "x1", "y1", "x2", "y2", "people", "free_width_m")


class Counted:
    """Answers one question for the harness: how many extra seconds does this walk cost on this day, at this minute?"""
    def __init__(self, campus, path, speed):
        self.speed = speed
        self.c, self.rows, self.unmatched = campus, defaultdict(list), 0
        self.runs = defaultdict(set)
        found = {}
        for n, r in enumerate(csv.DictReader(line for line in open(path) if not line.startswith("#")), 1):
            missing = [k for k in COLUMNS if not r.get(k)]
            if missing:
                raise ValueError(f"{path}, data row {n}: no {', '.join(missing)}")
            at = tuple(float(r[k]) for k in ("x1", "y1", "x2", "y2"))
            m = float(r["metres"]) if r.get("metres") else None
            if (at, m) not in found:
                found[at, m] = campus.walk_at(at[:2], at[2:], m)
            day, run = int(r["weekday"]), int(r["run"])
            self.runs[day].add(run)
            if found[at, m] is None:                             # a walk outside this trip's part of the map
                self.unmatched += 1
                continue
            self.rows[day, run, found[at, m]].append(
                (float(r["minute_from"]), float(r["minute_to"]), float(r["people"]), float(r["free_width_m"])))
        self.runs = {d: sorted(x) for d, x in self.runs.items()}
        if not self.rows:
            raise ValueError(f"{path}: no walk in it is on this map")

    def extra(self, link, day, minute):
        runs = self.runs.get(day % 7)
        if not runs:
            return 0.0
        run = runs[day // 7 % len(runs)]                      # each week uses the next run, so days differ
        for m0, m1, people, width in self.rows.get((day % 7, run, self.c.walk[link]), ()):
            if m0 <= minute < m1:
                metres = self.c.metres(link)
                return metres / self.speed * (1 / share_of_speed(people / max(metres * width, 1.0)) - 1)
        return 0.0
