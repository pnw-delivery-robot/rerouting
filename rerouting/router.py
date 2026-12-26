"""Which way to go, and when to change. Poster Algorithm 2, corrected. No ROS in here, so it can be tested alone.

    r = Router(campus, history, settings)
    r.start(start, goal, day, minute)      -> list of link ids
    r.at_junction(node, day, minute, seen) -> list of link ids still to drive   seen = {link: extra seconds seen ahead}
    r.stalled(link, metres_in, waited_s, day, minute) -> None (keep waiting) or the way round, from the link's start
                                              r.stuck says whether waiting is all that is left
    A blocked walk is closed for closed_minutes. If that leaves no way at all, the answer is to wait and call the person.
"""
import math


class Router:
    def __init__(self, campus, history, settings):
        self.c, self.h, self.s = campus, history, settings
        self.plan, self.goal, self.seen, self.switches, self.driven, self.backs = [], None, {}, 0, set(), 0
        self.closed = {}                                    # walk -> (day, minute) it opens again; outlives a trip
        self.stuck = False                                  # after stalled(): there is no way round, a person is needed

    @property
    def speed(self):
        """The pace the cart really keeps, once it has driven enough; the robot's service speed before that."""
        return self.h.speed if self.s.use_history and self.h else self.s.speed_mps

    # --- cost ------------------------------------------------------------------------------------------------
    def plain(self, link):
        return self.c.metres(link) / self.speed

    def extra(self, link, day, minute):
        """Learned delay, or what the cart saw on this trip if that is worse. Never the sum of the two."""
        walk = self.c.walk[link]
        past = self.h.extra(walk, day, minute) if self.s.use_history else 0.0
        return max(past, self.seen.get(walk, 0.0))

    def cost(self, day, minute):
        def f(link, wait):
            until = self.closed.get(self.c.walk[link])
            if until and (day, minute) < until:
                return None
            x = self.extra(link, day, minute + wait / 60)
            return self.plain(link) + x
        return f

    # --- decisions -------------------------------------------------------------------------------------------
    def start(self, start, goal, day, minute):
        self.goal, self.seen, self.switches, self.driven, self.backs = goal, {}, 0, set(), 0
        cost_now = self.cost(day, minute)
        plain, _ = self.c.route(start, goal, lambda i, w: None if cost_now(i, w) is None else self.plain(i))
        best, cost = self.c.route(start, goal, self.cost(day, minute))
        self.plan = plain or []
        if best and self.c.cost_of(self.plan, self.cost(day, minute)) - cost > self.s.switch_s:
            self.plan = best
        return self.plan

    def at_junction(self, node, day, minute, seen=()):
        if self.plan and self.c.links[self.plan[0]][0] != node and self.c.end(self.plan[0]) == node:
            self.driven.add(self.c.walk[self.plan[0]])
            self.plan = self.plan[1:]
        for link, extra in dict(seen).items():              # kept for the whole trip: forgetting it makes the cart shuttle
            w = self.c.walk[link]
            self.seen[w] = max(extra, self.seen.get(w, 0.0))
        if node == self.goal or self.switches >= self.s.max_switches:
            return self.plan
        cost = self.cost(day, minute)
        best, new = self.c.route(node, self.goal, cost)
        need, again = self.s.switch_s, bool(best) and any(self.c.walk[i] in self.driven for i in best)
        if again and self.backs:
            need += self.s.backtrack_s                      # one turn back may be right; a second one must really pay
        if best and best != self.plan and self.c.cost_of(self.plan, cost) - new > need:
            self.plan, self.switches, self.backs = best, self.switches + 1, self.backs + again
        return self.plan

    def stalled(self, link, metres_in, waited_s, day, minute):
        """Wait about as long as going round would cost, at most max_wait_s, then go round. Nobody knows how long a
        stall lasts; waiting as long as the other choice costs is the standard answer to that (the ski-rental rule)."""
        walk, self.stuck = self.c.walk[link], True
        if (day, minute) < self.closed.get(walk, (0, 0)):
            return None                                     # already turned back here once: a person's job now
        rest = self.plan[1:]
        back = metres_in / self.speed + self.s.uturn_s
        cost = self.cost(day, minute)
        go = lambda i, w: None if self.c.walk[i] == walk else cost(i, w + back)
        way, t = self.c.route(self.c.links[link][0], self.goal, go)
        ahead = (self.c.metres(link) - metres_in) / self.speed + self.c.cost_of(rest, cost)
        if way is None:
            return None                                     # no way round: wait, and tell the person beside the cart
        self.stuck = False
        if waited_s < min(back + t - ahead, self.s.max_wait_s):
            return None
        self.closed[walk] = (day, minute + self.s.closed_minutes)
        self.plan, self.driven = way, {walk}                # going back was forced, so earlier walks are open again
        return way
