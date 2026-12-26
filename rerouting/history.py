"""What the cart remembers: extra seconds per walk, by time. Poster Algorithm 1, corrected.

The poster averages whole durations. We average only the EXTRA seconds over plain driving, so a walk nobody has
driven is judged at the cart's real speed, and no data means "no delay known".
Three averages, each pulled toward the one before it with the poster's w = n / (n + k):
    with class start times:     this walk  ->  near a class start or not  ->  which five minutes around it
    without class start times:  this walk  ->  weekday group and 15-minute slot (needs far more trips)
Then, near a class start, one more question: is THIS class change bigger or smaller than the others on this walk?
11:00 at PNW moves fifteen times as many classes as 08:00, and one average for both is wrong for both.
"""
import csv
import sqlite3
from collections import defaultdict
from datetime import date


class History:
    def __init__(self, settings):
        self.s = settings
        # key -> [weight, weighted seconds, day of last update, worst single delay, its weight]
        self.sums = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])
        self._size = {}                                     # answers of size(), until the walk teaches something new

    def _keys(self, walk, weekday, minute):
        s, g = self.s, self.s.group_of[weekday]
        yield walk
        if s.starts.get(g):
            phase = s.phase(weekday, minute)
            yield walk, phase is not None
            if phase is not None:
                yield walk, "phase", phase
                yield walk, "change", s.class_start(weekday, minute), phase
        else:
            yield walk, g, int(minute // s.slot_minutes)

    def learn(self, walk, day, minute, extra_s, weight=1.0):
        """day: whole days since any fixed Monday."""
        extra_s = min(max(extra_s, 0.0), self.s.obs_cap_s)
        for old in [k for k in self._size if k[0] == walk]:
            del self._size[old]
        for key in self._keys(walk, day % 7, minute):
            a = self.sums[key]
            fade = 0.5 ** ((day - a[2]) / self.s.half_life_days)
            worst, w = (extra_s, weight) if extra_s >= a[3] else (a[3], a[4] * fade)
            a[:] = [a[0] * fade + weight, a[1] * fade + weight * extra_s, day, worst, w]

    def extra(self, walk, day, minute):
        if walk not in self.sums:
            return 0.0
        est = 0.0
        for key in self._keys(walk, day % 7, minute % 1440):
            if key == walk:
                pass
            elif key[1] == "change":
                return est * self.size(walk, key[2], day)
            a = self.sums.get(key)
            if a:
                fade = 0.5 ** ((day - a[2]) / self.s.half_life_days)
                n, total = (a[0] - a[4]) * fade, (a[1] - a[4] * a[3]) * fade     # the single worst trip never counts:
                est = (total + self.s.k * est) / (n + self.s.k)                  # a delay has to happen twice
            # no data at this level: keep the level above
        return est

    def size(self, walk, change, day):
        """How big this class change is on this walk: seconds lost at it, over what the average change would have cost at
        the same minutes. 1 = like the others. Pulled toward 1 by k ordinary trips."""
        key = walk, change, day
        if key not in self._size:
            seen = usual = 0.0
            whole, near = self.sums.get((walk, True)), 0.0
            if whole and whole[0]:
                near = whole[1] / whole[0]
            for p in self.s.phases:
                here, all_ = self.sums.get((walk, "change", change, p)), self.sums.get((walk, "phase", p))
                if here and all_[0]:
                    fade = 0.5 ** ((day - here[2]) / self.s.half_life_days)
                    seen += here[1] * fade
                    usual += here[0] * fade * all_[1] / all_[0]
            pull = self.s.k * near
            self._size[key] = (seen + pull) / (usual + pull) if usual + pull > 0 else 1.0
        return self._size[key]


class TripLog:
    """Every stretch driven, one row, in one SQLite file. The averages can always be rebuilt from it.
    A row says where the walk is (x1, y1, x2, y2), not only its number: the campus map gets renumbered."""
    COLUMNS = ("trip", "map", "link", "walk", "x1", "y1", "x2", "y2", "day", "minute", "weekday", "predicted_s",
               "actual_s", "plain_s", "stopped_s", "turned_deg", "people", "cause", "complete", "teaches")

    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute(f"CREATE TABLE IF NOT EXISTS stretch ({', '.join(self.COLUMNS)})")

    def add(self, **row):
        self.db.execute(f"INSERT INTO stretch VALUES ({','.join('?' * len(self.COLUMNS))})",
                        [row.get(c) for c in self.COLUMNS])
        self.db.commit()

    def rebuild(self, history, campus=None):
        """With a campus, rows find their walk by position. Rows whose walk is gone from the map teach nothing."""
        found, self.lost = {}, 0
        for walk, x1, y1, x2, y2, day, minute, actual, plain in self.db.execute(
                "SELECT walk, x1, y1, x2, y2, day, minute, actual_s, plain_s FROM stretch WHERE teaches "
                "ORDER BY day, minute"):
            if campus:
                at = (x1, y1, x2, y2)
                if at not in found:
                    found[at] = campus.walk_at((x1, y1), (x2, y2), plain * history.s.speed_mps)
                walk = found[at]
                if walk is None:
                    self.lost += 1
                    continue
            history.learn(walk, day, minute, actual - plain)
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
