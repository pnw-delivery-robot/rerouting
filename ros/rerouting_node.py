"""Links rerouting/ to Nav2's Route Server. Thin on purpose: every decision is in rerouting/router.py.

    ros2 launch ros/rerouting.launch.py             (this node, the Route Server and what starts it)
It starts in LOG-ONLY mode: it drives the shortest walk, writes the trip log and says on /rerouting/status what it would
have done. --steer lets it choose. Send a trip as JSON on /rerouting/go:
{"start": "SULB", "goal": "Calumet Hall"} or junction numbers.

in : /compute_and_track_route feedback (which edge the cart is on), TF map -> base_link,
     /perception/path_ahead (std_msgs/String, JSON: people, metres_seen, free_width_m, stall_cause)
out: /route_server/DynamicEdgesScorer/adjust_edges (extra seconds), /route_server/ReroutingService/reroute,
     one row per stretch in the trip log, /rerouting/status (text; "CALL ATTENDANT" when it needs a person)
Not here: a controller. Something else has to follow the Route Server's path (docs/on-the-robot.md).
"""
import argparse
import json
import math
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from action_msgs.msg import GoalStatus
from nav2_msgs.action import ComputeAndTrackRoute
from nav2_msgs.msg import EdgeCost
from nav2_msgs.srv import DynamicEdges
from rclpy.action import ActionClient
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rerouting.campus import Campus                             # noqa: E402
from rerouting.crowd import extra_seconds                       # noqa: E402
from rerouting.history import History, TripLog                  # noqa: E402
from rerouting.router import Router                             # noqa: E402

NOT_CROWDS = {"estop", "manual", "lost_position", "sensor_silent", "wheels_slipping",
              "turned_back"}   # these teach nothing


class ReroutingNode(Node):
    STALE_S = 1.0                                           # a position or a picture older than this is not used
    STILL_M = 0.5                                           # moved less than this in STILL_S: standing still
    STILL_S = 5.0
    DOOR_M = 3.0                                            # the server's radius_to_achieve_node: still at the start
    UNEXPLAINED_S = 60.0                                    # a longer stop that nothing explains teaches nothing
    OFF_M = 8.0                                             # further than this from its walk: something is wrong

    def __init__(self, graph, server_graph, settings, db=":memory:", now=None, steer=True, speedup=1.0):
        super().__init__("rerouting")
        self.c, self.s = Campus(graph), settings
        self.pieces = self.c.write_for_route_server(server_graph)
        self.link_of = {p: i for i, ps in self.pieces.items() for p in ps}
        self.log = TripLog(db)
        self.now = now or self._wall_now
        self.h = self.log.rebuild(History(settings), self.c, self.now()[0])
        self.r = Router(self.c, self.h, settings)
        self.tf = Buffer()
        self.tfl = TransformListener(self.tf, self)
        self.track = ActionClient(self, ComputeAndTrackRoute, "/compute_and_track_route")
        self.adjust = self.create_client(DynamicEdges, "/route_server/DynamicEdgesScorer/adjust_edges")
        self.reroute = self.create_client(Trigger, "/route_server/ReroutingService/reroute")
        self.create_subscription(String, "/perception/path_ahead", self.on_ahead, 5)
        self.ahead, self.link, self.trip, self.done, self.events = {}, None, 0, None, []
        self.server = None                                  # which Route Server took the trip
        self.turning_back, self.steer, self.ahead_at, self.speedup = False, steer, -1e9, speedup
        self.status = self.create_publisher(String, "/rerouting/status", 10)
        self.create_subscription(String, "/rerouting/go", self.on_go, 5)
        self.create_timer(1.0 / speedup, self.every_second)  # speedup: only the pretend drives run faster than life
        self.said, self.way_back = None, False
        self.say("steering" if steer else "log only: driving the shortest walk and writing down what I would have done")

    def on_go(self, msg):
        m = _json(msg.data)
        a, b = (self.c.place.get(x, x) if type(x) in (int, str) else None for x in (m.get("start"), m.get("goal")))
        if a != b and {a, b} <= set(self.c.nodes):
            self.go(a, b)
        else:
            self.say("ignored a trip I could not read")

    def say(self, text):
        if text != self.said:
            self.said = text
            self.events.append(("said", text))
            self.status.publish(String(data=text))
            self.get_logger().info(text)

    def _which_server(self):
        """The server speaks only when the cart changes edge, minutes apart, so silence says nothing. Its address does."""
        topic = "/compute_and_track_route/_action/feedback"
        return {bytes(p.endpoint_gid) for p in self.get_publishers_info_by_topic(topic)}

    def _wall_now(self):
        """(whole days since a Monday, minute of the day, seconds)"""
        d = datetime.now(ZoneInfo(self.s.timezone))
        return d.toordinal() - 1, d.hour * 60 + d.minute + d.second / 60, self.get_clock().now().nanoseconds / 1e9

    # --- a trip ------------------------------------------------------------------------------------------------
    def go(self, start, goal):
        day, minute, _ = self.now()
        self.trip, self.done, self.link, self.goal = self.trip + 1, None, None, goal
        self.turning_back, self.way_back, self.said = False, False, None
        plan = self.r.start(start, goal, day, minute)
        if not self.steer:
            wish, plan = plan, self.c.route(start, goal, lambda i, _: self.r.plain(i))[0]
            self.r.plan = plan or []
            if wish and wish != plan:
                self._wish(start, plan, wish, day, minute)
        if not plan:
            self.done = "no way"
            self.say("CALL ATTENDANT: no way to the goal")
            return
        self.events.append(("plan", list(plan)))
        self.push(plan, day, minute, clear=True).add_done_callback(lambda _, n=self.trip: self._send(n, start, goal))

    def _send(self, trip, start, goal):
        if trip != self.trip:
            return
        g = ComputeAndTrackRoute.Goal(start_id=start, goal_id=goal, use_start=False, use_poses=False)
        self.track.send_goal_async(g, lambda m: trip == self.trip and self.on_feedback(m)).add_done_callback(lambda f: self._accepted(f, trip))

    def _accepted(self, f, trip):
        if trip != self.trip:
            return
        if not f.result().accepted:
            self.done = "refused"
            self.say("CALL ATTENDANT: the Route Server refused the trip. Does it know where the cart is?")
            return
        self.server = self._which_server()
        f.result().get_result_async().add_done_callback(lambda r: self._finished(r, trip))

    def _finished(self, f, trip):
        if trip != self.trip:                               # the answer to an older trip says nothing about this one
            return
        ok = f.result().status == GoalStatus.STATUS_SUCCEEDED
        self._close_stretch(ok, cut_off=not ok)
        self.done = "arrived" if ok else "failed"
        self.say("arrived" if ok else "CALL ATTENDANT: the trip failed. Send it again")

    # --- costs to the server -------------------------------------------------------------------------------------
    def push(self, plan, day, minute, clear=False):
        """Extra seconds for every edge, split over its straight pieces. Leaving the chosen plan costs switch_s more,
        so the server picks the plan the router chose, also when it reroutes by itself."""
        q = DynamicEdges.Request()
        nodes = {self.c.links[i][0] for i in plan}
        cost = self.r.cost(day, minute)
        eta, t = self.c.arrivals(self.c.links[plan[0]][0], cost)[0] if plan else {}, 0.0
        for i in plan:                                      # the server knows no clock: use when we expect to get there
            eta[self.c.links[i][0]] = t
            t += cost(i, t) or 0.0
        for i, ps in self.pieces.items():
            a = self.c.links[i][0]
            x = 0.0
            if self.steer:                                  # the server counts at the service speed; we know the real pace
                x = self.r.extra(i, day, minute + eta.get(a, 0) / 60) + self.r.plain(i) - self.c.metres(i) / self.s.speed_mps
            leave = self.s.switch_s if a in nodes and i not in plan else 0.0
            lens = [math.dist(p, r) for p, r in zip(self.c.links[i][3], self.c.links[i][3][1:])]
            for k, p in enumerate(ps):
                share = lens[k] / sum(lens) if sum(lens) else 1 / len(ps)
                q.adjust_edges.append(EdgeCost(edgeid=p, cost=float(x * share + (leave if k == 0 else 0))))
        shut = {i for i in self.pieces if day * 1440 + minute < self.r.closed.get(self.c.walk[i], 0)}
        if self.turning_back and self.link is not None:
            shut.discard(self.c.twin[self.link])            # the way back out has to stay open
        q.closed_edges = [p for i in shut for p in self.pieces[i]]     # the server and the router share one list
        q.opened_edges = [p for i in self.pieces if i not in shut for p in self.pieces[i]]
        return self.adjust.call_async(q)

    def _change_route(self, plan, why):
        day, minute, _ = self.now()
        self.events.append((why, list(plan)))
        self.get_logger().info(f"changing route ({why})")
        self.push(plan, day, minute).add_done_callback(
            lambda _: self.reroute.call_async(Trigger.Request()))

    # --- while driving --------------------------------------------------------------------------------------------
    def on_feedback(self, msg):
        fb = msg.feedback
        link = self.link_of.get(fb.current_edge_id)
        if link is None or link == self.link:
            return
        self._follow_server(fb, link)
        day, minute, t = self.now()
        going_back = self.link is not None and self.turning_back and link == self.c.twin[self.link]
        self.first = self.link is None
        self._close_stretch(True)
        self.link, self.t_in, self.min_in, self.day_in = link, t, minute, day
        self.waited, self.stopped, self.turned, self.yaw, self.people, self.cause = 0.0, 0.0, 0.0, None, 0, None
        self.trail, self.left_early, self.t_at = [], False, -1e9
        self.turning_back, self.way_back = False, going_back
        if going_back:                                      # driving back to the junction: nothing to decide yet,
            self.cause = "turned_back"                      # and half a walk teaches nothing
            return
        before = self.r.plan
        expected = before[before.index(link):] if link in before else None
        plan = self.r.at_junction(self.c.links[link][0], day, minute, self._seen(link))
        if plan and plan != expected:
            if self.steer:
                self.left_early = plan[0] != link           # only the first metres of this walk get driven
                self._change_route(plan, "faster way")
            else:
                self._wish(self.c.links[link][0], expected or [], plan, day, minute)
                self.r.plan = expected or plan

    def _follow_server(self, fb, link):
        """Near the edge of a time slot the server can prefer a way a few seconds cheaper than ours.
        What it drives is what counts, so take its route over."""
        its = []
        for e in fb.route.edges:
            i = self.link_of.get(e.edgeid)
            if i is not None and (not its or its[-1] != i):
                its.append(i)
        if link in its and link in self.r.plan and its[its.index(link):] != self.r.plan[self.r.plan.index(link):]:
            self.r.plan = self.r.plan[:self.r.plan.index(link)] + its[its.index(link):]
            self.events.append(("took the server's route", list(self.r.plan)))

    def _wish(self, at, plan, wish, day, minute):
        a, b = (sum(map(self.c.metres, p)) for p in (plan, wish))
        cost = self.r.cost(day, minute)
        saves = self.c.cost_of(plan, cost) - self.c.cost_of(wish, cost)
        self.say(f"log only: would have gone another way, {b:.0f} m instead of {a:.0f} m, to save about {saves:.0f} s")
        self._write(self.log.wish, trip=self.trip, day=day, minute=minute, metres_now=a, metres_wished=b, saves_s=saves,
                    x_y="{:.0f} {:.0f}".format(*self.c.nodes[at]))

    def _write(self, what, **row):
        try:
            what(**row)
        except sqlite3.Error as e:                          # a lost row is better than a lost cart
            self.say(f"could not write the trip log: {e}")

    def _seen(self, link):
        a = self.ahead
        if not a.get("people") or self.now()[2] - self.ahead_at > 3:     # old news is no news
            return {}
        x = extra_seconds(a["people"], a["metres_seen"], a["free_width_m"], self.c.metres(link), self.r.speed)
        return {link: x} if x > 3 else {}

    def on_ahead(self, msg):
        m = _json(msg.data)
        good = {k: float(m.get(k, d)) for k, d in (("people", 0), ("metres_seen", 8), ("free_width_m", 2))
                if isinstance(m.get(k, d), (int, float)) and 0 <= m.get(k, d) < 1000}
        if len(good) < 3 or not isinstance(m.get("stall_cause", ""), (str, type(None))) or not m:
            self.say("ignored a message on /perception/path_ahead that I could not read")
            return
        self.ahead, self.ahead_at = dict(good, stall_cause=m.get("stall_cause")), self.now()[2]

    def every_second(self):
        if self.trip and not self.done and not self.adjust.service_is_ready():
            self.done = "server gone"
            self.say("CALL ATTENDANT: the Route Server is gone, stop the cart")
        elif self.trip and not self.done and self.server and self._which_server() != self.server:
            self.done = "server gone"                       # a new one has started and knows nothing of this trip
            self.say("CALL ATTENDANT: the Route Server started again and lost the trip. Stop the cart and send it again")
        if self.link is None or self.done:
            return
        day, minute, t = self.now()
        try:
            f = self.tf.lookup_transform("map", "base_link", self._latest())
        except TransformException:
            return
        age = (self.get_clock().now().nanoseconds - (f.header.stamp.sec * 10 ** 9 + f.header.stamp.nanosec)) / 1e9
        if age > self.STALE_S:                              # a frozen position looks exactly like a blocked cart
            self.trail, self.stopped, self.cause = [], 0.0, "lost_position"
            self.say("CALL ATTENDANT: position lost")
            return
        tr = f.transform
        x, y, yaw = tr.translation.x, tr.translation.y, 2 * math.atan2(tr.rotation.z, tr.rotation.w)
        if self.yaw is not None:
            self.turned += abs(math.remainder(yaw - self.yaw, math.tau))
        self.yaw = yaw
        self.people = max(self.people, self.ahead.get("people", 0) if t - self.ahead_at < 3 else 0)
        self.trail = [p for p in self.trail if t - p[0] <= self.STILL_S + 1] + [(t, x, y)]
        t0, x0, y0 = self.trail[0]
        if t - t0 < self.STILL_S:
            return
        if self._off_link(x, y) > self.OFF_M:               # it missed a junction, or its position jumped
            self.say("CALL ATTENDANT: the cart is not where the route says")
            self.cause = "lost_position"
            return
        if math.dist((x0, y0), (x, y)) >= self.STILL_M:
            self.stopped, self.said = 0.0, None             # moving again: the next stop starts from zero, and is said
            return
        if self.first and math.dist(self.c.links[self.link][3][0], (x, y)) < self.DOOR_M:
            self.t_in = t                                   # still loading at the door: not a delay on this walk
            return
        more = t - t0 if self.stopped == 0 and self.t_at < t0 else t - self.t_at
        self.waited += more
        self.t_at = t
        why = self.ahead.get("stall_cause") if t - self.ahead_at < 3 else None
        if why in NOT_CROWDS:
            self.cause, self.stopped = why, 0.0
            return
        self.stopped += more
        self.cause = self.cause or why or "blocked"
        if self.turning_back or self.way_back:              # blocked in front and now behind: a person's job
            if self.stopped > 30:
                self.say("CALL ATTENDANT: blocked while turning back")
            return
        if not self.steer:
            if self.stopped > 60:
                self.say("CALL ATTENDANT: blocked (log only, so I do not turn back)")
            return
        way = self.r.stalled(self.link, self._metres_in(x, y), self.stopped, day, minute)
        if way:
            self.turning_back, self.stopped, self.trail = True, 0.0, []
            self._change_route(way, "going round")
        elif self.stopped > 60 and self.r.stuck:
            self.say("CALL ATTENDANT: blocked and no way round")
        elif self.stopped > 30:
            self.say("blocked: waiting a little before going round")

    @staticmethod
    def _latest():
        from rclpy.time import Time
        return Time()

    def _metres_in(self, x, y):
        return self._project(x, y)[1]

    def _off_link(self, x, y):
        return self._project(x, y)[0]

    def _project(self, x, y):
        best, along, out = 1e9, 0.0, 0.0
        pts = self.c.links[self.link][3]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            n = math.dist((ax, ay), (bx, by)) or 1e-9
            u = min(max(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / n ** 2, 0), 1)
            d = math.dist((x, y), (ax + u * (bx - ax), ay + u * (by - ay)))
            if d < best:
                best, out = d, along + u * n
            along += n
        return best, out

    def _close_stretch(self, complete, cut_off=False):
        if self.link is None:
            return
        day_now, _, t = self.now()
        plain, actual = self.r.plain(self.link), t - self.t_in
        complete = complete and not self.turning_back and not self.left_early
        teaches = self.cause not in NOT_CROWDS and not self.left_early and not cut_off   # a walk left at once says nothing
        if self.waited > self.UNEXPLAINED_S and self.ahead_at < 0:      # nobody tells us why it stood still: it may have
            teaches, self.cause = False, "unexplained stop"             # been an e-stop, or driven by hand
        walk = self.c.walk[self.link]
        pts = self.c.links[self.link][3]
        (x1, y1), (x2, y2) = self.c.ends(walk)
        self._write(self.log.add, trip=self.trip, map=self.c.version, link=self.link, x1=x1, y1=y1, x2=x2, y2=y2,
                     metres=self.c.metres(self.link), service_mps=self.s.speed_mps, day=self.day_in, minute=self.min_in,
                     weekday=self.day_in % 7, predicted_s=plain + self.r.extra(self.link, self.day_in, self.min_in),
                     actual_s=actual if complete else plain + self.waited, stopped_s=self.waited,
                     turned_deg=round(max(0, math.degrees(self.turned) - _bends(pts))), people=self.people,
                     cause=self.cause, complete=complete, teaches=teaches)
        if teaches:
            before, odd = self.h.speed, self.h.odd
            if complete and not self.waited and not self.people:
                self.h.drove(self.c.metres(self.link), actual)
            self.h.learn(walk, self.day_in, self.min_in, actual - self.r.plain(self.link) if complete else self.waited)
            if abs(self.h.speed / before - 1) > 0.05:       # what it learned so far was judged at the wrong pace
                self.say(f"the cart really drives {self.h.speed:.2f} m/s, not {before:.2f}: using that from now on")
                self.h = self.r.h = self.log.rebuild(History(self.s), self.c, day_now)
            if self.h.odd and not odd:
                self.say(f"the log says {self.h.odd:.2f} m/s and the robot says {self.s.speed_mps:.2f}. Please check: was "
                         "most of it driven in crowds, or is service_speed wrong?")
        self.link = None


def _json(text):
    try:
        m = json.loads(text)
        return m if isinstance(m, dict) else {}
    except ValueError:
        return {}


def _bends(pts):
    """Degrees the walk itself turns, so only the cart's own swerving is counted."""
    h = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(pts, pts[1:])]
    return sum(abs(math.degrees(math.remainder(b - a, math.tau))) for a, b in zip(h, h[1:]))


def server_params(server_graph, speed_mps):
    """ros/route_server.yaml with its two blanks filled in."""
    import yaml
    cfg = yaml.safe_load((Path(__file__).resolve().parent / "route_server.yaml").read_text())
    p = cfg["route_server"]["ros__parameters"]
    p["graph_filepath"], p["TimeScorer"]["max_vel"] = str(server_graph), float(speed_mps)
    return cfg


def main():
    import rclpy

    from rerouting import robot
    from rerouting.settings import load
    a = argparse.ArgumentParser()
    a.add_argument("--graph", default=robot.graph())
    a.add_argument("--server-graph", required=True)
    a.add_argument("--db", default="trips.db")
    a.add_argument("--steer", action="store_true")
    a, rest = a.parse_known_args()
    rclpy.init(args=rest)
    node = ReroutingNode(a.graph, a.server_graph, load(), a.db, steer=a.steer)
    rclpy.spin(node)


if __name__ == "__main__":
    main()
