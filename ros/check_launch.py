"""Starts ros/rerouting.launch.py as the robot would, sends one trip, and waits for the first plan."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ["ROS_DOMAIN_ID"] = str(101 + os.getpid() % 100)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import rclpy                                                   # noqa: E402
from geometry_msgs.msg import TransformStamped                 # noqa: E402
from nav_msgs.msg import Path as NavPath                       # noqa: E402
from std_msgs.msg import String                                # noqa: E402
from tf2_ros import TransformBroadcaster                       # noqa: E402

from rerouting import robot                                    # noqa: E402
from rerouting.campus import Campus                            # noqa: E402


def main():
    c = Campus(robot.graph())
    x, y = c.nodes[c.place["SULB"]]
    tmp = Path(tempfile.mkdtemp())
    p = subprocess.Popen(["ros2", "launch", str(ROOT / "ros/rerouting.launch.py"), f"db:={tmp / 't.db'}"],
                         stdout=open(tmp / "log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
    rclpy.init()
    n, plans, said = rclpy.create_node("someone"), [], []
    br, go = TransformBroadcaster(n), n.create_publisher(String, "/rerouting/go", 5)
    n.create_subscription(NavPath, "/plan", plans.append, 5)
    n.create_subscription(String, "/rerouting/status", lambda m: said.append(m.data), 10)
    began, sent = time.time(), 0
    while not plans and time.time() - began < 60:
        t = TransformStamped()
        t.header.stamp, t.header.frame_id, t.child_frame_id = n.get_clock().now().to_msg(), "map", "base_link"
        t.transform.translation.x, t.transform.translation.y, t.transform.rotation.w = x, y, 1.0
        br.sendTransform(t)
        if time.time() - sent > 8 and go.get_subscription_count():
            go.publish(String(data=json.dumps({"start": "SULB", "goal": "Calumet Hall"})))
            sent = time.time()
        rclpy.spin_once(n, timeout_sec=0.05)
    os.killpg(p.pid, signal.SIGKILL)
    ok = bool(plans) and len(plans[-1].poses) > 100
    print(f"{'PASS' if ok else 'FAIL'}  launch: " + (f"a plan of {len(plans[-1].poses)} points after {time.time() - began:.0f} s"
                                                    if ok else (tmp / "log").read_text()[-1500:]))
    return not ok


if __name__ == "__main__":
    os._exit(main())
