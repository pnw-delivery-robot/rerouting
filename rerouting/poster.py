"""Andre's Algorithms 1 and 2 as printed on poster v4, behind the same three calls as Router. For comparison only.
Where the poster leaves a choice open it is marked CHOICE."""
import math
from collections import defaultdict


class Poster:
    def __init__(self, campus, k=5, v_nominal=1.2, bin_minutes=15, tau=10, backtrack=120):
        self.c, self.k, self.v, self.b, self.tau, self.back = campus, k, v_nominal, bin_minutes, tau, backtrack
        self.sums = defaultdict(lambda: [0, 0.0])
        self.plan, self.goal, self.passed = [], None, set()

    def predict(self, link, minute):                        # Algorithm 1
        n, total = self.sums.get((link, int(minute % 1440 // self.b)), (0, 0.0))
        w = n / (n + self.k)
        return w * (total / n if n else 0) + (1 - w) * self.c.metres(link) / self.v

    def learn(self, link, minute, actual_s):
        a = self.sums[link, int(minute % 1440 // self.b)]
        a[0] += 1
        a[1] += actual_s

    def start(self, start, goal, day, minute):
        self.goal, self.passed = goal, {start}
        self.plan, _ = self.c.route(start, goal, lambda i, w: self.predict(i, minute + w / 60))
        return self.plan

    def at_junction(self, node, day, minute, seen=()):      # Algorithm 2, one turn of the loop
        if self.plan and self.c.links[self.plan[0]][0] != node:
            self.plan = self.plan[1:]
        self.passed.add(node)
        if node == self.goal:
            return self.plan
        seen = dict(seen)                                   # rebuilt every time: nothing seen earlier is kept
        c = lambda i, w: self.predict(i, minute + w / 60) + seen.get(i, 0.0)
        back = lambda i, w: c(i, w) + (self.back if self.c.end(i) in self.passed else 0)   # CHOICE: any junction passed
        alt, cost = self.c.route(node, self.goal, back)
        if alt and alt != self.plan and self.c.cost_of(self.plan, c) - cost > self.tau:
            self.plan = alt
        return self.plan

    def stalled(self, *_):                                  # CHOICE: it only decides at intersections
        return None
