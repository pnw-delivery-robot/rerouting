"""Everything the robot needs from this repo:    ros2 launch ros/rerouting.launch.py [steer:=true] [db:=trips.db]

Writes the map the Route Server can read, starts the Route Server and what switches it on, and starts the rerouting node.
Log-only unless steer:=true. The robot must already publish where it is (TF map -> base_link)."""
import sys
import tempfile
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ros")]


def start(context):
    import yaml

    from rerouting import robot
    from rerouting.campus import Campus
    from rerouting_node import server_params

    tmp = Path(tempfile.mkdtemp(prefix="rerouting_"))
    graph, params = tmp / "campus.geojson", tmp / "route_server.yaml"
    Campus(robot.graph()).write_for_route_server(graph)
    params.write_text(yaml.safe_dump(server_params(graph, robot.service_speed())))
    steer = LaunchConfiguration("steer").perform(context).lower() == "true"
    node = [sys.executable, str(ROOT / "ros/rerouting_node.py"), "--server-graph", str(graph),
            "--db", LaunchConfiguration("db").perform(context)] + ["--steer"] * steer
    return [
        Node(package="nav2_route", executable="route_server", name="route_server", output="screen",
             parameters=[str(params)]),
        Node(package="nav2_lifecycle_manager", executable="lifecycle_manager", name="lifecycle_manager_route",
             output="screen", parameters=[{"autostart": True, "node_names": ["route_server"]}]),
        ExecuteProcess(cmd=node, output="screen", respawn=True, respawn_delay=2.0),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("steer", default_value="false", description="true: it may choose the route"),
        DeclareLaunchArgument("db", default_value="trips.db", description="where the trip log is kept"),
        OpaqueFunction(function=start),
    ])
