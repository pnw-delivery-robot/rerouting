# On the robot

## What it needs

- ROS 2 Jazzy with `nav2_route`, `nav2_msgs` and `nav2_lifecycle_manager` (tested with nav2_route 1.3.13), plus `pyyaml`
- `campus-delivery-robot` cloned beside this repo, or `ROBOT_REPO=/path/to/it`
- the robot's position: TF `map` → `base_link`, in the campus map's metres
- something that follows the path: the Route Server publishes `/plan`, and a Nav2 controller has to drive it.
  **Nobody has connected that yet.** It is the largest missing piece.

## Start it

```
ros2 launch ros/rerouting.launch.py                 # log only
ros2 launch ros/rerouting.launch.py steer:=true     # it may choose the route
ros2 topic pub --once /rerouting/go std_msgs/String '{data: "{\"start\": \"SULB\", \"goal\": \"Calumet Hall\"}"}'
ros2 topic echo /rerouting/status
```

`python3 ros/check_launch.py` does this on a desk, with a pretend position, and says PASS or FAIL.

| Name | Type | Direction | What |
| --- | --- | --- | --- |
| `/rerouting/go` | `std_msgs/String`, JSON | in | a trip: names from the map, or junction ids |
| `/perception/path_ahead` | `std_msgs/String`, JSON | in, optional | `people`, `metres_seen`, `free_width_m`, `stall_cause` |
| `/rerouting/status` | `std_msgs/String` | out | plain words. `CALL ATTENDANT` when it needs the person next to the cart |
| `/compute_and_track_route` | action, Nav2 | out | the trip. Its feedback says which edge the cart is on |
| `/route_server/DynamicEdgesScorer/adjust_edges` | service, Nav2 | out | extra seconds per edge, and closed edges |
| `/route_server/ReroutingService/reroute` | service, Nav2 | out | "look again", after the costs changed |

Without `/perception/path_ahead` it still learns, but it cannot see a crowd before entering it. `stall_cause` is how the
robot says why it stands still: `estop`, `manual`, `lost_position`, `sensor_silent` and `wheels_slipping` teach nothing.

## Things about the Route Server that cost us time

- **It refuses the map as it is in the robot's repo** ("Failed to convert the key: surface to a value"), because of empty
  fields, and it draws straight lines between junctions. So the launch file writes a copy with both fixed.
- **It adds the scorers' numbers.** With `DistanceScorer` it added metres to seconds: it then left the busy walk only at 260 s
  of delay, where 170 s is right. We use `TimeScorer` + `DynamicEdgesScorer`. If our node dies, the server still
  has plain driving times and gives the shortest way.
- **It has no clock.** We send each edge the delay for the time the cart should get there, and send again at every junction.
- **Asked for a new route in the middle of a walk, it plans from the junction behind the cart** and turns it round. So we
  ask only at junctions, or when the cart really has to go back.
- **It needs the robot's position before it accepts a trip**, and it ignores a polite stop while a trip runs.

## The log

`trips.db` is one SQLite file, one row per walk. Copy it off the robot after a day. `python3 -m rerouting.history trips.db
trips.csv` makes a spreadsheet: walk, date, entry and exit time, slot, predicted and actual seconds, seconds stopped, people
seen, cause. Rows name walks by position, so the log survives a renumbered map. It holds no pictures and no names.

## From logging to steering

1. **Drive log-only** for two weeks of classes. Look at `trips.csv`: are the same walks slow in the same slots?
2. **Compare.** The status says what it would have chosen. Would it have been right?
3. **Steer with the person next to the cart**, on the main route, and stop if it changes route without a reason you can see.

The rule that starts log-only is in the code (`--steer` is off by default), not only in this page.
