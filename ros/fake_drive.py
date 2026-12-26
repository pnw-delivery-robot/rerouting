"""Drives a pretend cart along whatever path the REAL Route Server publishes. Real: route server, its tracker, our node,
services, TF. Pretend: the cart, the crowd, the clock (sped up).   python ros/fake_drive.py <case> """
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import rclpy
import yaml
from geometry_msgs.msg import TransformStamped
from lifecycle_msgs.srv import ChangeState
from nav_msgs.msg import Path as NavPath
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import QoSProfile
from std_msgs.msg import String
from tf2_ros import TransformBroadcaster

os.environ["ROS_DOMAIN_ID"] = str(1 + os.getpid() % 100)     # runs never hear each other
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ros")]
from rerouting_node import ReroutingNode, server_params                       # noqa: E402
from rerouting import robot                                   # noqa: E402
from rerouting.campus import Campus                            # noqa: E402
from rerouting.settings import load                             # noqa: E402

GRAPH = robot.graph()
FAST = 12.0                                                    # pretend seconds per real second
TUESDAY = (1, 15 * 60.0 + 16)                                    # 15:16: classes just ended, the next start at 15:30


class Cart(Node):
    """Follows /plan at the service speed, slower in the crowd, and stands still at a block."""
    def __init__(self, clock, slow, block, case="", sees=None):
        super().__init__("pretend_cart")
        self.clock, self.slow, self.block, self.path, self.i, self.xy = clock, slow, block, [], 0, None
        self.br, self.case, self.sees, self.t = TransformBroadcaster(self), case, sees, 0.0
        self.pub = self.create_publisher(String, "/perception/path_ahead", 5)
        self.create_subscription(NavPath, "/plan", self.on_plan, QoSProfile(depth=10))
        self.last, self.yaw, self.metres, self.n = clock(), 0.0, 0.0, 0
        self.create_timer(0.02, self.step)

    def on_plan(self, m):
        self.path = [(p.pose.position.x, p.pose.position.y) for p in m.poses]
        self.i = 0
        if self.xy is None:
            self.xy = self.path[0]

    def step(self):
        now = self.clock()
        dt, self.last = now - self.last, now
        if self.xy is None:
            return
        self.t += dt
        go = robot.service_speed() * self.slow(self.xy) * dt
        if self.case == "stop_and_go" and self.t % 24 > 16:    # eight seconds still, sixteen moving: a busy walk, not a block
            go = 0
        if self.case == "estop" and 60 < self.t < 90:
            go = 0
            self.pub.publish(String(data=json.dumps({"stall_cause": "estop"})))
        elif self.sees:
            n = self.sees(self.xy, self.yaw)
            self.pub.publish(String(data=json.dumps({"people": n, "metres_seen": 8, "free_width_m": 2})))
        while go > 0 and self.i < len(self.path):
            tx, ty = self.path[self.i]
            d = math.dist(self.xy, (tx, ty))
            if d < 1e-6:
                self.i += 1
                continue
            s = min(go, d)
            nxt = (self.xy[0] + (tx - self.xy[0]) * s / d, self.xy[1] + (ty - self.xy[1]) * s / d)
            if self.block and math.dist(nxt, self.block) < 1.0 and math.dist(nxt, self.block) < math.dist(self.xy, self.block):
                break
            self.yaw = math.atan2(ty - self.xy[1], tx - self.xy[0])
            self.xy, go, self.metres = nxt, go - s, self.metres + s
        if self.case == "position_lost" and 80 < self.t < 200:  # the cart drives on, its position freezes
            return
        t = TransformStamped()
        t.header.stamp, t.header.frame_id, t.child_frame_id = self.get_clock().now().to_msg(), "map", "base_link"
        off = 1.3 if self.case == "beside_the_line" else 0.0
        t.transform.translation.x = self.xy[0] - off * math.sin(self.yaw)
        t.transform.translation.y = self.xy[1] + off * math.cos(self.yaw)
        t.transform.rotation.z, t.transform.rotation.w = math.sin(self.yaw / 2), math.cos(self.yaw / 2)
        self.br.sendTransform(t)


def near_line(xy, pts, r=2.0):
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        n = math.dist((ax, ay), (bx, by)) or 1e-9
        u = min(max(((xy[0] - ax) * (bx - ax) + (xy[1] - ay) * (by - ay)) / n ** 2, 0), 1)
        if math.dist(xy, (ax + u * (bx - ax), ay + u * (by - ay))) < r:
            return True
    return False


def drive(case):
    tmp = Path(tempfile.mkdtemp())
    t0 = time.time()
    clock = lambda: (time.time() - t0) * FAST
    day, minute = TUESDAY[0] + 70, TUESDAY[1]
    now = lambda: (day, minute + clock() / 60, clock())
    rclpy.init()
    settings = load()
    c = Campus(GRAPH)
    start, goal = c.place["SULB"], c.place["Calumet Hall"]
    route, _ = c.route(start, goal, lambda i, _: c.metres(i))
    first, long = route[0], route[1]                       # by place on the route: numbers change with the map
    node = ReroutingNode(GRAPH, tmp / "campus.geojson", settings, tmp / "trips.db", now,
                         steer=case != "log_only", speedup=FAST)
    south = route[5:8]                                         # the main walk's southern part, 120 m
    crowd = case in ("learned", "log_only")
    if crowd:                                                  # six earlier Tuesdays and Thursdays in the same slot, at 0.4
        for week in range(4, 10):                              # of its speed on the southern part
            for day_ in (1, 3):
                for link in south:
                    node.h.learn(node.c.walk[link], day_ + 7 * week, minute, 1.5 * node.c.metres(link) / settings.speed_mps)
    slow = lambda xy: 0.4 if crowd and any(near_line(xy, node.c.links[i][3]) for i in south) else 1.0
    block = None
    if case in ("blocked", "two_blocks"):
        (ax, ay), (bx, by) = node.c.links[long][3][0], node.c.links[long][3][-1]
        block = (ax + (bx - ax) * 0.4, ay + (by - ay) * 0.4)
    second = None
    if case == "two_blocks":                                   # one in front, and one behind once it has turned round
        block, second = (ax + (bx - ax) * 0.6, ay + (by - ay) * 0.6), (ax + (bx - ax) * 0.2, ay + (by - ay) * 0.2)
    cfg = server_params(tmp / "campus.geojson", settings.speed_mps)
    (tmp / "p.yaml").write_text(yaml.safe_dump(cfg))
    exe = subprocess.check_output(["ros2", "pkg", "prefix", "nav2_route"], text=True, stderr=subprocess.DEVNULL).strip()
    launch_server = lambda: subprocess.Popen(
        [f"{exe}/lib/nav2_route/route_server", "--ros-args", "--params-file", str(tmp / "p.yaml")],
        stdout=open(tmp / "server.log", "w"), stderr=subprocess.STDOUT)
    server, killed = launch_server(), False
    sees = None
    if case == "crowd_ahead":                                  # a packed second walk, seen from its start: people the cart can count
        sees = lambda xy, yaw: 14 if near_line(xy, node.c.links[first][3]) and math.dist(xy, node.c.links[long][3][0]) < 8 else 0
        slow = lambda xy: 0.2 if near_line(xy, node.c.links[long][3]) else 1.0
    cart = Cart(clock, slow, block, case, sees)
    ex = SingleThreadedExecutor()
    ex.add_node(node)
    ex.add_node(cart)
    try:
        cs = node.create_client(ChangeState, "/route_server/change_state")

        def switch_on():                                       # what a lifecycle manager does
            cs.wait_for_service(20)
            for step in (1, 3):
                q = ChangeState.Request()
                q.transition.id = step
                f = cs.call_async(q)
                ex.spin_until_future_complete(f, 15)
                assert f.result().success, (tmp / "server.log").read_text()[-800:]
        switch_on()
        node.track.wait_for_server(10)
        cart.xy = node.c.nodes[start]
        until = time.time() + 1.5                              # the server refuses a trip until it can see the cart's position
        while time.time() < until:
            ex.spin_once(0.05)
        began = clock()
        node.go(start, goal)
        again = case != "new_goal"
        while node.done is None and clock() - began < (1000 if case == "two_blocks" else 1800):
            ex.spin_once(0.05)
            if second and node.turning_back:
                cart.block = second
            if not again and clock() - began > 60:             # a new trip while the first one runs
                node.go(node.c.end(route[2]), goal)
                again = True
            if case in ("server_dies", "server_restarts") and clock() - began > 60 and not killed:
                server.kill()
                killed = True
                if case == "server_restarts":
                    server.wait(5)
                    time.sleep(1)
                    server = launch_server()
                    time.sleep(2)
                    switch_on()
        rows = node.log.db.execute("SELECT link, round(metres), round(predicted_s), round(actual_s), round(stopped_s), turned_deg, cause, complete FROM stretch").fetchall()
        if node.done == "failed":
            print((tmp / "server.log").read_text()[-1500:], file=sys.stderr)
        return {"case": case, "end": node.done, "seconds": round(clock() - began), "metres": round(cart.metres),
                "changes": sum(e[0] in ("faster way", "going round") for e in node.events),
                "shortest": next((e[1] for e in node.events if e[0] == "plan"), None) == route,
                "events": node.events, "log": rows}
    finally:
        server.kill()                                          # it ignores a polite stop while a trip is running
        server.wait(5)
        node.destroy_node()
        cart.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    out = drive(sys.argv[1] if len(sys.argv) > 1 else "quiet")
    print(json.dumps(out, indent=1))
