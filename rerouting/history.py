"""What the cart remembers: extra seconds per walk and 15-minute slot. The poster's Algorithm 1, with one change.

The poster averages whole durations. We average only the EXTRA seconds over plain driving, so a walk nobody has driven
is judged at the cart's real speed, and no data means "no delay known". The weight is the poster's w = n / (n + k).

Averaging does not fix a wrong speed by itself. The walk driven every day would get its true time and the walk never
driven would keep the wrong one, so a speed set too fast makes every untried way look quick, for ever. So the cart's
real pace is measured over ALL walks together and used for all of them, driven or not.
"""
import csv
import sqlite3
from collections import defaultdict, deque
from datetime import date
from statistics import median

PACE_FROM = 30                                              # stretches needed before the measured pace is believed
PACE_MIN_M = 20                                             # shorter stretches say little about speed


class History:
    def __init__(self, settings):
        self.s = settings
        self.sums = defaultdict(lambda: [0.0, 0.0, 0])      # (walk, days, slot) -> [weight, weighted seconds, last day]
        self.paces, self.speed = deque(maxlen=300), settings.speed_mps

    def _key(self, walk, day, minute):
        return walk, self.s.group_of[day % 7], int(minute % 1440 // self.s.slot_minutes)

    def drove(self, metres, seconds):
        """A whole stretch, driven from end to end."""
        if metres >= PACE_MIN_M and seconds > 0:
            self.paces.append(metres / seconds)
            if len(self.paces) >= PACE_FROM:                # the middle one: most stretches meet no crowd
                self.speed = median(self.paces)

    def learn(self, walk, day, minute, extra_s, weight=1.0):
        """day: whole days since any fixed Monday."""
        a = self.sums[self._key(walk, day, minute)]
        fade = 0.5 ** ((day - a[2]) / self.s.half_life_days)
        extra_s = min(max(extra_s, 0.0), self.s.obs_cap_s)
        a[:] = [a[0] * fade + weight, a[1] * fade + weight * extra_s, day]

    def extra(self, walk, day, minute):
        a = self.sums.get(self._key(walk, day, minute))
        if not a:
            return 0.0
        fade = 0.5 ** ((day - a[2]) / self.s.half_life_days)
        return a[1] * fade / (a[0] * fade + self.s.k)       # = w * average, with w = n / (n + k)


class TripLog:
    """Every stretch driven, one row, in one SQLite file. The averages can always be rebuilt from it.
    A row says where the walk is (x1, y1, x2, y2), not only its number: the campus map gets renumbered."""
    COLUMNS = ("trip", "map", "link", "x1", "y1", "x2", "y2", "metres", "day", "minute", "weekday",
               "predicted_s", "actual_s", "stopped_s", "turned_deg", "people", "cause", "complete", "teaches")

    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute(f"CREATE TABLE IF NOT EXISTS stretch ({', '.join(self.COLUMNS)})")

    def add(self, **row):
        self.db.execute(f"INSERT INTO stretch VALUES ({','.join('?' * len(self.COLUMNS))})",
                        [row.get(c) for c in self.COLUMNS])
        self.db.commit()

    def rebuild(self, history, campus):
        """Rows find their walk by position. Rows whose walk is gone from the map teach nothing."""
        rows = self.db.execute("SELECT x1, y1, x2, y2, metres, day, minute, actual_s, stopped_s, complete FROM stretch "
                               "WHERE teaches ORDER BY day, minute").fetchall()
        for r in rows:
            if r[9]:
                history.drove(r[4], r[7])
        found, self.lost = {}, 0
        for x1, y1, x2, y2, metres, day, minute, actual, stopped, complete in rows:
            at = (x1, y1, x2, y2)
            if at not in found:
                found[at] = campus.walk_at((x1, y1), (x2, y2), metres)
            if found[at] is None:
                self.lost += 1
                continue
            history.learn(found[at], day, minute, actual - metres / history.speed if complete else stopped)
        return history

    def write_csv(self, path):
        """The traversal log of the README's contract, for a spreadsheet."""
        head = ["trip", "link", "x1", "y1", "x2", "y2", "date", "entry_time", "exit_time", "time_bin", "predicted_s",
                "actual_s", "stopped_s", "people", "cause", "complete"]
        with open(path, "w", newline="") as f:
            out = csv.writer(f)
            out.writerow(head)
            for r in self.db.execute("SELECT trip, link, x1, y1, x2, y2, day, minute, predicted_s, actual_s, stopped_s,"
                                     " people, cause, complete FROM stretch ORDER BY rowid"):
                r = list(r)
                day, minute = r[6], r[7]
                r[6:8] = [date.fromordinal(day + 1).isoformat(), clock(minute), clock(minute + r[9] / 60),
                          int(minute // 15)]
                out.writerow([round(v, 1) if isinstance(v, float) else v for v in r])


def clock(minute):
    s = round(minute * 60) % 86400
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        raise SystemExit("python -m rerouting.history trips.db trips.csv")
    TripLog(sys.argv[1]).write_csv(sys.argv[2])
