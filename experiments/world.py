"""A pretend campus day on the REAL walkway graph. When classes change is real (class_times.yaml here). How many
people walk where, and how much they slow the cart, is invented: nobody has measured PNW.
All policies meet exactly the same crowds, events and noise (common random numbers)."""
import math
import random
from dataclasses import dataclass
from pathlib import Path

import yaml

SEES_M = 8.0
GIVE_UP = 3600.0
GROUP = {0: "MW", 2: "MW", 1: "TR", 3: "TR"}
_times = yaml.safe_load((Path(__file__).resolve().parent / "class_times.yaml").read_text())
PNW = {g: [int(t[:2]) * 60 + int(t[3:]) for t in ts] for g, ts in _times["starts"].items()}
SIZE = {(g, m): n / max(map(max, _times["sections"].values()))              # 1 = the busiest class change of the week
        for g, ns in _times["sections"].items() for m, n in zip(PNW[g], ns)}
OTHER = {"MW": [540, 600, 660, 720, 780, 840, 900, 960], "TR": [540, 615, 690, 765, 840, 915, 990]}   # an invented term


@dataclass
class Trip:
    n: int
    day: int
    minute: float
    event: tuple = None          # (walk, share of the way along, seconds it lasts)


class World:
    def __init__(self, campus, start, goal, seed, speed, crowd=(), slow_to=1.0, bell=None, events=0.05, blocks=None,
                 pulse=(-15, 0), stops_after=None, people=None, own_sizes=False):
        """crowd: walks that fill up at class change. slow_to: the cart's speed there, as a share of normal, at the
        busiest change. pulse: from when to when around a class start (PNW's classes end 15 minutes before the next
        ones start). own_sizes: how big each class change is has nothing to do with the class counts. people: counts from a file (sumo/), used instead of all that."""
        self.c, self.start, self.goal, self.seed = campus, start, goal, seed
        self.speed = speed                                  # what the pretend cart really drives, crowds aside
        self.crowd, self.slow_to, self.bell = set(crowd), slow_to, bell or PNW
        self.events, self.blocks, self.pulse, self.stops_after = events, blocks, pulse, stops_after
        self.people = people
        r = random.Random(f"{seed}/sizes")
        self.size = {k: r.uniform(0.1, 1.0) for k in SIZE} if own_sizes else SIZE

    def trips(self, first, count, per_day=5):
        """Five deliveries each weekday between 9:00 and 17:00."""
        out = []
        for n in range(first, first + count):
            r = random.Random(f"{self.seed}/trip/{n}")
            d = int(n / per_day)
            day = d // 5 * 7 + d % 5
            t = Trip(n, day, r.uniform(540, 1020))
            if self.blocks:
                t.event = (r.choice(self.blocks), r.uniform(0.05, 0.95), math.inf)
            elif r.random() < self.events:
                t.event = (r.choice(self.near), r.uniform(0.05, 0.95), r.uniform(60, 300))
            out.append(t)
        return out

    @property
    def near(self):
        if not hasattr(self, "_near"):
            r, _ = self.c.route(self.start, self.goal, lambda i, _: self.c.metres(i))
            self._near = [self.c.walk[i] for i in r]
        return self._near

    def crowd_extra(self, link, day, minute):
        if self.people:
            return self.people.extra(link, day, minute)
        if self.c.walk[link] not in self.crowd or self.slow_to >= 1 or (self.stops_after and day >= self.stops_after):
            return 0.0
        for s in self.bell.get(GROUP.get(day % 7), ()):
            if s + self.pulse[0] <= minute < s + self.pulse[1]:
                size = random.Random(f"{self.seed}/pulse/{day}/{s}").lognormvariate(-0.06, 0.35)
                size *= self.size.get((GROUP[day % 7], s), 0.7)
                return self.c.metres(link) / self.speed * (1 / self.slow_to - 1) * size
        return 0.0

    def hindsight(self, trip):
        ev = trip.event

        def cost(link, wait):
            x = self.crowd_extra(link, trip.day, trip.minute + wait / 60)
            if ev and self.c.walk[link] == ev[0]:
                x += max(0.0, ev[2] - wait)
            return None if math.isinf(x) else self.c.metres(link) / self.speed + x
        return self.c.route(self.start, self.goal, cost)[1]

    def drive(self, trip, policy, learn=None, leave_later=0.0):
        """Returns (seconds, links driven, route changes). Raises nothing: a cart that never arrives gets GIVE_UP."""
        c, day, m0, ev = self.c, trip.day, trip.minute + leave_later, trip.event
        t, node, driven, changes = 0.0, self.start, [], 0
        policy.start(self.start, self.goal, day, m0)
        first = True
        while node != self.goal and t < GIVE_UP:
            r = random.Random(f"{self.seed}/noise/{trip.n}/{len(driven)}")
            seen = {}
            for i in policy.plan[:1] if first else policy.plan[1:2]:   # like the real node: only the walk straight ahead
                x = self.crowd_extra(i, day, m0 + t / 60)
                if x > 3:
                    seen[i] = x * r.lognormvariate(0, 0.3)  # judged from the first metres, so not exact
                if ev and c.walk[i] == ev[0] and ev[2] > t:
                    along = ev[1] if c.walk[i] == i else 1 - ev[1]
                    if along * c.metres(i) <= SEES_M:
                        seen[i] = seen.get(i, 0) + min(ev[2] - t, GIVE_UP)
            before = list(policy.plan) if first else policy.plan[1:]
            plan = policy.at_junction(node, day, m0 + t / 60, seen)
            changes += plan != before
            first = False
            link = plan[0]
            plain = c.metres(link) / self.speed
            actual = plain * r.gauss(1, 0.04) + self.crowd_extra(link, day, m0 + t / 60)
            waited, turned = 0.0, None
            if ev and c.walk[link] == ev[0]:
                along = ev[1] if c.walk[link] == link else 1 - ev[1]
                reach = t + along * actual
                while reach + waited < ev[2] and t + waited < GIVE_UP:
                    waited += 5
                    turned = policy.stalled(link, along * c.metres(link), waited, day, m0 + (reach + waited) / 60)
                    if turned:
                        break
            if turned:
                back = along * actual + waited + along * plain + 10
                if learn:
                    learn(link, day, m0 + t / 60, plain + waited, waited, seen)
                t += back
                driven += [link, c.twin[link]]
                changes += 1
                first = True
                continue
            if learn:
                learn(link, day, m0 + t / 60, actual + waited, waited, seen)
            t += actual + waited
            driven.append(link)
            node = c.end(link)
        return min(t, GIVE_UP), driven, changes
