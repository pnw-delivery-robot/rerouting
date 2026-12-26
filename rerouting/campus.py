"""The walkway graph: read the team's GeoJSON, search it, and write the copy Nav2's Route Server can load."""
import hashlib
import heapq
import json
import math
import os
from collections import defaultdict


class Campus:
    """nodes: id -> (x, y). links: id -> (start, end, metres, points). Indoor links and loops are left out."""

    def __init__(self, path):
        text = open(path).read()
        raw, self.version = json.loads(text), hashlib.sha256(text.encode()).hexdigest()[:8]
        self.nodes, self.links, self.name, self.place = {}, {}, {}, {}
        for f in raw["features"]:
            p, g = f["properties"], f["geometry"]
            if g["type"] == "Point":
                self.nodes[p["id"]] = tuple(g["coordinates"][:2])
                if (p.get("metadata") or {}).get("name"):
                    self.place[p["metadata"]["name"]] = p["id"]
        for f in raw["features"]:
            p, g = f["properties"], f["geometry"]
            m = p.get("metadata") or {}
            if g["type"] == "Point" or m.get("indoor") or p["startid"] == p["endid"]:
                continue
            pts = [tuple(q[:2]) for line in g["coordinates"] for q in line]
            self.links[p["id"]] = (p["startid"], p["endid"], sum(map(math.dist, pts, pts[1:])), pts)
            self.name[p["id"]] = m.get("name") or f"link {p['id']}"
        self.out = defaultdict(list)
        for i, (a, b, _, _) in self.links.items():
            self.out[a].append(i)
        self.twin = {}                                      # the same walk in the other direction
        by_shape = {(a, b, round(m, 1), tuple(pts)): i for i, (a, b, m, pts) in self.links.items()}
        for i, (a, b, m, pts) in self.links.items():
            self.twin[i] = by_shape.get((b, a, round(m, 1), tuple(reversed(pts))), i)
        self.walk = {i: min(i, self.twin[i]) for i in self.links}     # one id per walk, both directions

    def walk_at(self, p, q, metres=None, near_m=5.0):
        """The walk between two points, whatever its number. The map is renumbered when it is corrected, so logs, crowd
        files and tests name a walk by where it is. First by both ends; if an end was moved, by the middle. With metres,
        a walk of another length is not taken. None when nothing fits within near_m."""
        def gap(i, middle):
            if metres is not None and abs(self.metres(i) - metres) > 0.25 * metres + 3:
                return math.inf
            a, b = self.ends(i)
            if middle:
                return math.dist(_middle(a, b), _middle(p, q))
            return min(max(math.dist(a, p), math.dist(b, q)), max(math.dist(a, q), math.dist(b, p)))
        for middle in (False, True) if metres is not None else (False,):
            g, _, i = min((gap(i, middle), abs(self.metres(i) - (metres or 0)), i) for i in {self.walk[k] for k in self.links})
            if g <= near_m:
                return i
        return None

    def ends(self, link):
        """Where a walk starts and ends: its name on any map."""
        a, b, _, _ = self.links[link]
        return self.nodes[a], self.nodes[b]

    def metres(self, link):
        return self.links[link][2]

    def end(self, link):
        return self.links[link][1]

    def route(self, start, goal, cost):
        """Cheapest list of links. cost(link, seconds_from_now) -> seconds, or None for closed."""
        best, came = self.arrivals(start, cost, goal)
        if goal not in best:
            return None, math.inf
        links, n = [], goal
        while n != start:
            links.append(came[n])
            n = self.links[came[n]][0]
        return links[::-1], best[goal]

    def arrivals(self, start, cost, goal=None):
        """Dijkstra: seconds until each junction, and the link it is reached by."""
        best, came, heap = {start: 0.0}, {}, [(0.0, start)]
        while heap:
            c, n = heapq.heappop(heap)
            if n == goal:
                break
            if c > best[n]:
                continue
            for i in self.out[n]:
                w = cost(i, c)
                if w is None:
                    continue
                m = self.links[i][1]
                if c + w < best.get(m, math.inf):
                    best[m], came[m] = c + w, i
                    heapq.heappush(heap, (c + w, m))
        return best, came

    def cost_of(self, links, cost):
        t = 0.0
        for i in links:
            w = cost(i, t)
            if w is None:
                return math.inf
            t += w
        return t

    def write_for_route_server(self, path):
        """Straight pieces only (the Route Server ignores bends) and no empty fields (it refuses to load them).
        Returns {our link id: [piece ids]}. Junction ids stay the same."""
        feats, pieces = [], {}
        used = set(self.nodes) | set(self.links)
        fresh = iter(range(max(used) + 1, 65536))           # ids are uint16 in nav2_msgs
        for n, (x, y) in self.nodes.items():
            feats.append(_point(n, x, y))
        bend = {}
        for i, (a, b, _, pts) in sorted(self.links.items()):
            key = tuple(pts) if self.walk[i] == i else tuple(reversed(pts))
            mids = bend.get(key)
            if mids is None:
                mids = []
                for x, y in key[1:-1]:
                    n = next(fresh)
                    feats.append(_point(n, x, y))
                    mids.append(n)
                bend[key] = mids
            chain = [a] + (mids if self.walk[i] == i else mids[::-1]) + [b]
            pieces[i] = []
            for j, (u, v) in enumerate(zip(chain, chain[1:])):
                e = i if j == 0 else next(fresh)
                pieces[i].append(e)
                feats.append({"type": "Feature", "properties": {"id": e, "startid": u, "endid": v,
                              "metadata": {"link": i}}, "geometry": {"type": "MultiLineString",
                              "coordinates": [[list(pts[j]), list(pts[j + 1])]]}})
        half = f"{path}.{os.getpid()}"                      # whole or not at all: the server may be reading it
        with open(half, "w") as f:
            json.dump({"type": "FeatureCollection", "name": "campus_for_route_server", "features": feats}, f)
        os.replace(half, path)
        return pieces


def _middle(p, q):
    return (p[0] + q[0]) / 2, (p[1] + q[1]) / 2


def _point(i, x, y):
    return {"type": "Feature", "properties": {"id": i, "frame": "map"},
            "geometry": {"type": "Point", "coordinates": [x, y]}}
