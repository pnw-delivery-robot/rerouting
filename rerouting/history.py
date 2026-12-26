"""What the cart remembers: extra seconds per walk and 15-minute slot. The poster's Algorithm 1, with one change.

The poster averages whole durations. We average only the EXTRA seconds over plain driving, so a walk nobody has driven
is judged at the cart's real speed, and no data means "no delay known". The weight is the poster's w = n / (n + k).

Averaging does not fix a wrong speed by itself. The walk driven every day would get its true time and the walk never
driven would keep the wrong one, so a speed set too fast makes every untried way look quick, for ever. So the cart's
real pace is measured over ALL walks together and used for all of them, driven or not.
"""
import csv
import os
import sqlite3
from collections import defaultdict, deque
from datetime import date
from statistics import median

PACE_FROM = 30                                              # stretches needed before the measured pace is believed
PACE_MIN_M = 20                                             # shorter stretches say little about speed
PACE_OK = 0.7, 1.5                                          # as a share of the service speed. Outside: not believed, see odd


class History:
    def __init__(self, settings):
        self.s = settings
        self.sums = defaultdict(lambda: [0.0, 0.0, 0])      # (walk, days, slot) -> [weight, weighted seconds, last day]
        self.paces = deque(maxlen=300)                      # each as a share of the service speed
        self.speed, self.odd = settings.speed_mps, None     # the pace to use; the measured one if it is too odd to use

    def _key(self, walk, day, minute):
        day += int(minute // 1440)                          # after midnight it is the next day
        return walk, self.s.group_of[day % 7], int(minute % 1440 // self.s.slot_minutes)

    def drove(self, metres, seconds, service_mps=None):
        """A whole stretch, driven from end to end, without a stop and with nobody seen in the way. service_mps: the
        speed the cart was told to drive then, if that was another one."""
        if metres >= PACE_MIN_M and seconds > 0:
            self.paces.append(metres / seconds / (service_mps or self.s.speed_mps))
            if len(self.paces) >= PACE_FROM:
                share = median(self.paces)                  # the middle one: most stretches meet no crowd
                # A cart told to drive 0.55 does not drive 0.3 on free walks. If the log says so, most of it was driven
                # in crowds, or the robot's number is wrong. A person has to look; until then the robot's number counts.
                ok = PACE_OK[0] <= share <= PACE_OK[1]
                self.speed = self.s.speed_mps * (share if ok else 1)
                self.odd = None if ok else share * self.s.speed_mps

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
    COLUMNS = ("trip", "map", "link", "x1", "y1", "x2", "y2", "metres", "service_mps", "day", "minute",
               "weekday", "predicted_s", "actual_s", "stopped_s", "turned_deg", "people", "cause", "complete", "teaches")

    WISH = ("trip", "day", "minute", "metres_now", "metres_wished", "saves_s", "x_y")

    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, timeout=0.2)        # never hold up the cart for a file
        self.db.execute(f"CREATE TABLE IF NOT EXISTS wish ({', '.join(self.WISH)})")
        self.db.execute(f"CREATE TABLE IF NOT EXISTS stretch ({', '.join(self.COLUMNS)})")

    def add(self, **row):
        self.db.execute(f"INSERT INTO stretch VALUES ({','.join('?' * len(self.COLUMNS))})",
                        [row.get(c) for c in self.COLUMNS])
        self.db.commit()

    def wish(self, **row):
        """Log-only: what it would have done. The answer to "was it right?" is in the stretches driven after it."""
        self.db.execute("INSERT INTO wish VALUES (?,?,?,?,?,?,?)", [row.get(c) for c in self.WISH])
        self.db.commit()

    def rebuild(self, history, campus, today=None):
        """Rows find their walk by position. Rows whose walk is gone from the map teach nothing, nor do rows from the
        future (a computer whose clock was wrong). Each row is judged at the pace the cart kept AROUND THAT TIME: after
        the cart's speed is changed, old trips must not look late."""
        rows = [r for r in self.db.execute(
            "SELECT x1, y1, x2, y2, metres, day, minute, actual_s, stopped_s, complete, people, service_mps FROM stretch "
            "WHERE teaches ORDER BY day, minute") if today is None or r[5] <= today]
        clean = [(n, r[4] / r[7]) for n, r in enumerate(rows) if r[9] and not r[8] and not r[10] and r[4] >= PACE_MIN_M]
        for n, pace in clean[-history.paces.maxlen:]:
            history.drove(pace * 100, 100, rows[n][11])
        found, self.lost, lo, hi, speed = {}, 0, 0, 0, history.speed
        for n, (x1, y1, x2, y2, metres, day, minute, actual, stopped, complete, *_) in enumerate(rows):
            while hi < len(clean) and clean[hi][0] <= n + 150:
                hi += 1
            while lo < hi and clean[lo][0] < n - 150:
                lo += 1
            if n % 10 == 0 and hi - lo >= PACE_FROM:        # often enough: the pace does not jump from row to row
                then = median(p for _, p in clean[lo:hi])
                speed = then if 0.5 <= then / history.speed <= 2 else history.speed
            at = (x1, y1, x2, y2)
            if at not in found:
                found[at] = campus.walk_at((x1, y1), (x2, y2), metres)
            if found[at] is None:
                self.lost += 1
                continue
            history.learn(found[at], day, minute, actual - metres / speed if complete else stopped)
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
        with open(f"{os.path.splitext(path)[0]}_wishes.csv", "w", newline="") as f:
            out = csv.writer(f)
            out.writerow(["trip", "date", "time", "metres_driven_way", "metres_wished_way", "predicted_saving_s", "at_x_y"])
            for trip, day, minute, a, b, s, xy in self.db.execute("SELECT * FROM wish ORDER BY rowid"):
                out.writerow([trip, date.fromordinal(day + 1).isoformat(), clock(minute), round(a), round(b), round(s), xy])


def clock(minute):
    s = round(minute * 60) % 86400
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        raise SystemExit("python -m rerouting.history trips.db trips.csv")
    if not os.path.exists(sys.argv[1]):
        raise SystemExit(f"there is no log at {sys.argv[1]}")
    TripLog(sys.argv[1]).write_csv(sys.argv[2])
