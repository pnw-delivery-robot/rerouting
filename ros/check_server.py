"""Checks against the REAL nav2_route server (no cart).   python ros/check_server.py  -> runs/server_checks.json"""
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ["ROS_DOMAIN_ID"] = str(101 + os.getpid() % 100)
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ros")]
import rclpy                                                   # noqa: E402
import yaml                                                    # noqa: E402
from geometry_msgs.msg import TransformStamped                 # noqa: E402
from lifecycle_msgs.srv import ChangeState                     # noqa: E402
from nav2_msgs.action import ComputeAndTrackRoute, ComputeRoute  # noqa: E402
from nav2_msgs.msg import EdgeCost                             # noqa: E402
from nav2_msgs.srv import DynamicEdges                         # noqa: E402
from rclpy.action import ActionClient                          # noqa: E402
from std_srvs.srv import Trigger                               # noqa: E402
from tf2_ros import TransformBroadcaster                       # noqa: E402

from rerouting_node import ReroutingNode, server_params                       # noqa: E402
from rerouting import robot                                   # noqa: E402
from rerouting.campus import Campus                            # noqa: E402
from rerouting.settings import load                             # noqa: E402

GRAPH = robot.graph()
MAP = Campus(GRAPH)
TRIP = MAP.place["SULB"], MAP.place["Calumet Hall"]
BASE = MAP.route(*TRIP, lambda i, _: MAP.metres(i))[0]


class Server:
    def __init__(self, node, graph, change=None):
        self.n, tmp = node, Path(tempfile.mkdtemp())
        cfg = server_params(graph, robot.service_speed())
        cfg["route_server"]["ros__parameters"].update(change or {})
        (tmp / "p.yaml").write_text(yaml.safe_dump(cfg))
        exe = subprocess.check_output(["ros2", "pkg", "prefix", "nav2_route"], text=True, stderr=subprocess.DEVNULL).strip()
        self.log = tmp / "log"
        self.p = subprocess.Popen([f"{exe}/lib/nav2_route/route_server", "--ros-args", "--params-file", str(tmp / "p.yaml")],
                                  stdout=open(self.log, "w"), stderr=subprocess.STDOUT)
        cs = node.create_client(ChangeState, "/route_server/change_state")
        cs.wait_for_service(20)
        self.up = True
        for step in (1, 3):
            q = ChangeState.Request()
            q.transition.id = step
            self.up = self.up and self.wait(cs.call_async(q)).success
        self.compute = ActionClient(node, ComputeRoute, "/compute_route")

    def wait(self, f):
        rclpy.spin_until_future_complete(self.n, f, timeout_sec=15)
        return f.result()

    def route(self, a, b):
        self.compute.wait_for_server(10)
        h = self.wait(self.compute.send_goal_async(ComputeRoute.Goal(start_id=a, goal_id=b, use_poses=False)))
        return self.wait(h.get_result_async()).result

    def stop(self):
        self.p.kill()
        self.p.wait(5)
        time.sleep(0.5)


def new_node():
    d = Path(tempfile.mkdtemp())
    return ReroutingNode(GRAPH, d / "g.geojson", load(), d / "t.db", lambda: (71, 900.0, 0.0)), d / "g.geojson"


def links(node, r):
    out = []
    for e in r.route.edges:
        i = node.link_of[e.edgeid]
        if not out or out[-1] != i:
            out.append(i)
    return out


def length(path):
    p = [(q.pose.position.x, q.pose.position.y) for q in path.poses]
    return sum(map(math.dist, p, p[1:]))


def committed_file():
    """The graph exactly as it is in the repo."""
    node, _ = new_node()
    s = Server(node, GRAPH)
    why = [x for x in s.log.read_text().splitlines() if "ERROR" in x]
    s.stop()
    node.destroy_node()
    return {"loads": s.up, "server_says": why[0].split("]: ")[-1] if why else ""}


def same_route(cases=200):
    node, g = new_node()
    s = Server(node, g)
    rnd, bad, worst_len, worst_cost, n = random.Random(7), [], 0, 0, 0
    ids = sorted(node.c.nodes)
    while n < cases:
        a, b = rnd.sample(ids, 2)
        node.h.sums.clear()
        day, minute = rnd.randrange(5) + 70, rnd.uniform(540, 1000)
        for w in rnd.sample(sorted(set(node.c.walk.values())), 60):
            for k in range(rnd.randrange(1, 8)):
                node.h.learn(w, day - 7 * k, minute, rnd.uniform(0, 120))
        plan = node.r.start(a, b, day, minute)
        if not plan:
            continue
        n += 1
        node.now = lambda: (day, minute, 0.0)
        s.wait(node.push(plan, day, minute, clear=True))
        r = s.route(a, b)
        ours = node.c.cost_of(plan, node.r.cost(day, minute))
        worst_len = max(worst_len, abs(length(r.path) - sum(map(node.c.metres, plan))))
        worst_cost = max(worst_cost, abs(r.route.route_cost - ours))
        if links(node, r) != plan:
            bad.append((a, b))
    s.stop()
    node.destroy_node()
    return {"cases": n, "different_routes": len(bad), "worst_cost_gap_s": round(worst_cost, 3), "worst_length_gap_m": round(worst_len, 2)}


def turning_point(change, seconds_only):
    """How many seconds of delay on the south walk before the server leaves it."""
    node, g = new_node()
    s = Server(node, g, change)
    base = links(node, s.route(*TRIP))
    south = node.pieces[base[7]]                                # the 84 m walk past the middle
    out = None
    for x in range(10, 600, 10):
        q = DynamicEdges.Request()
        # the documented contract sends whole predicted seconds per edge; ours sends only the extra
        for i, ps in node.pieces.items():
            pts = node.c.links[i][3]
            for p, u, v in zip(ps, pts, pts[1:]):
                q.adjust_edges.append(EdgeCost(edgeid=p, cost=float((0 if seconds_only else math.dist(u, v) / node.s.speed_mps)
                                                                    + (x / len(south) if p in south else 0))))
        s.wait(node.adjust.call_async(q))
        if links(node, s.route(*TRIP)) != base:
            out = x
            break
    s.stop()
    node.destroy_node()
    return out


def replans_from_behind():
    """Ask the server for a new route when the cart is 60 m along an 80 m walk (the team's graph, empty fields removed).
    80 s of delay lies ahead. Going on costs 80 s. Going back 60 m and round costs 75 + 43 = 118 s."""
    node, g = new_node()
    raw = json.loads(GRAPH.read_text())
    for f in raw["features"]:
        if f["properties"].get("metadata"):
            f["properties"]["metadata"] = {k: v for k, v in f["properties"]["metadata"].items() if v is not None}
    g.write_text(json.dumps(raw))
    s = Server(node, g)
    br, got = TransformBroadcaster(node), []
    long = node.c.links[BASE[1]]
    (ax, ay), (bx, by) = long[3][0], long[3][-1]
    door = node.c.nodes[TRIP[0]]

    def at(xy, secs):
        end = time.time() + secs
        while time.time() < end:
            t = TransformStamped()
            t.header.stamp, t.header.frame_id, t.child_frame_id = node.get_clock().now().to_msg(), "map", "base_link"
            t.transform.translation.x, t.transform.translation.y, t.transform.rotation.w = *xy, 1.0
            br.sendTransform(t)
            for _ in range(5):
                rclpy.spin_once(node, timeout_sec=0.004)
    at(door, 1.0)
    ac = ActionClient(node, ComputeAndTrackRoute, "/compute_and_track_route")
    ac.wait_for_server(10)
    ac.send_goal_async(ComputeAndTrackRoute.Goal(start_id=TRIP[0], goal_id=TRIP[1], use_poses=False), lambda m: got.append(m.feedback))
    at(door, 0.5)
    for k in range(1, 49):                                     # quickly along the first walk, then 60 m into the second
        at((door[0] + (ax - door[0]) * k / 48, door[1] + (ay - door[1]) * k / 48), 0.03)
    for k in range(1, 121):
        at((ax + (bx - ax) * 0.75 * k / 120, ay + (by - ay) * 0.75 * k / 120), 0.03)
    before = node.link_of.get(got[-1].current_edge_id)
    q = DynamicEdges.Request(adjust_edges=[EdgeCost(edgeid=node.pieces[BASE[2]][0], cost=80.0)])
    s.wait(node.adjust.call_async(q))
    s.wait(node.reroute.call_async(Trigger.Request()))
    at((ax + (bx - ax) * 0.75, ay + (by - ay) * 0.75), 3.0)
    new = [node.link_of[e.edgeid] for e in got[-1].route.edges]
    old = [node.link_of[e.edgeid] for e in got[0].route.edges]
    s.stop()
    node.destroy_node()
    return {"cart_was_on_link": before, "route_changed": new != old, "new_route": new,
            "turns_back": bool(new) and node.c.links[new[0]][0] == long[0]}


OLD = {"edge_cost_functions": ["DistanceScorer", "DynamicEdgesScorer"], "DistanceScorer": {"plugin": "nav2_route::DistanceScorer"}}
CHECKS = {"graph_as_committed": committed_file, "same_route_as_our_planner": same_route,
          "leaves_south_walk_at_s__metres_plus_seconds": lambda: turning_point(OLD, False),
          "leaves_south_walk_at_s__ours": lambda: turning_point(None, True), "reroute_asked_mid_walk": replans_from_behind}

if __name__ == "__main__":
    if len(sys.argv) > 1:                                      # one check, in its own process and its own ROS domain
        rclpy.init()
        print("RESULT " + json.dumps(CHECKS[sys.argv[1]]()))
        os._exit(0)
    ps = {c: subprocess.Popen([sys.executable, __file__, c], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) for c in CHECKS}
    out = {}
    for c, p in ps.items():
        lines = [x for x in p.communicate(timeout=300)[0].splitlines() if x.startswith("RESULT ")]
        out[c] = json.loads(lines[0][7:]) if lines else "did not run"
    (ROOT / "runs").mkdir(exist_ok=True)
    (ROOT / "runs/server_checks.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
