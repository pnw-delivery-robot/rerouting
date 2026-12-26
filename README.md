# Adaptive time-sensitive rerouting

Senior design project (Andre Cereno, CS; supervised by Dr. Shuhui Grace Yang) for the PNW campus delivery robot. The robot
logs how long each sidewalk segment takes, learns when and where delays recur, and reroutes mid-delivery when another path
is predicted to be faster.

**Status, 26 Dec 2026: works in simulation, not on the cart.** This code was built by Claude from Andre's poster (v4), for
Andre to review. Nothing here has been driven by a real cart, and nobody has measured a crowd at PNW yet.

**What we found, simulation only:**

- **The idea works when a crowd is heavy and regular.** On places it was never tuned on it saves about 7 s of a 13-minute
  trip on average, and 35 to 40 s on the trips that would meet the crowd. With mild crowds it saves nothing.
- **The cart's speed matters more than the learning.** The poster's 1.2 m/s, on a cart that drives 0.55, loses about 20 s a
  trip in most cases. With the right speed, the poster's own averages work as well as anything we tried, so this code uses them.
- **A blocked path needs its own rule.** With the poster's rules as printed, about half of those trips never arrive. Here
  every one arrives.
- **So: log first, do not steer yet.** The program starts in log-only mode. [What fails and why](docs/results.md).

![The two ways from SULB to Calumet Hall](docs/routes.png)

## Try it in five minutes (no robot, no ROS)

You need Python 3.10 or newer. The campus map and the cart's speed are read from the robot's repo, so clone both side by side:

```
git clone https://github.com/pnw-delivery-robot/rerouting
git clone --depth 1 https://github.com/pnw-delivery-robot/campus-delivery-robot
cd rerouting
python3 -m pip install -r requirements.txt
./check.sh quick                             # the tests, a few seconds
python3 -m experiments.run dev --only heavy  # pretend trips with heavy crowds, about a minute
```

`./check.sh` runs everything. It needs ROS 2 Jazzy with Nav2 for the last part: [on the robot](docs/on-the-robot.md).

## Read next

| Page | For |
| --- | --- |
| [How it works](docs/how-it-works.md) | anyone: the idea with one worked example, then the parts |
| [What changed from the poster](docs/for-review.md) | Andre and Dr. Yang: every change, the reason, and the open choices |
| [Results](docs/results.md) | what was tested, what passed, what failed |
| [On the robot](docs/on-the-robot.md) | whoever starts it: ROS 2, topics, the log, how to go from logging to steering |
| [People on the walks](sumo/README.md) | whoever runs SUMO or counts people: the file we read |

## Plan (from the poster, v4)

| Step | What | Status |
| --- | --- | --- |
| 1 | Trip logger: segment, time slot, predicted and actual duration | built: `rerouting/history.py`, `TripLog` |
| 2 | Delay predictor `PredictTime(e, t)`: 15-minute slots, shrunk toward plain driving time (k = 5) | built: `rerouting/history.py`, `History` |
| 3 | Cost update: predicted times become edge costs in the Nav2 Route Server | built, checked on the real Route Server with a pretend cart: `ros/` |
| 4 | Reroute check `AdaptiveDelivery`: switch when time saved > τ = 10 s, 120 s backtrack penalty | built: `rerouting/router.py` |
| 5 | SUMO with the real campus map, recurring and sudden delays | delays tested with invented crowds (`experiments/`); reads SUMO output (`sumo/`); **waiting for the campus crowd model** |
| 6 | Drive it: log real trips, then compare | next |

## The contract with the robot

Only three things cross between this repo and
[campus-delivery-robot](https://github.com/pnw-delivery-robot/campus-delivery-robot). Neither the map nor the speed is copied
here; both are read from that repo when a program starts.

1. **Map and speed, robot → this repo.** `cart_navigation/graphs/pnw_hammond.geojson` (map of 25 Dec 2026: 285 points, 678
   directed links, 16 of them indoors and closed to the cart; SULB → Calumet Hall is 325.5 m) and `drivetrain.service_speed`
   in `params/cart.yaml` (0.55 m/s, decided 26 Dec 2026). **Ids change whenever the map is corrected**, so everything kept
   here names a walk by where its two ends are.
2. **Edge costs, this repo → robot.** `/route_server/DynamicEdgesScorer/adjust_edges` (`nav2_msgs/srv/DynamicEdges`): the
   **extra** seconds on each edge. `TimeScorer` adds the plain driving time. Not `DistanceScorer`: metres plus seconds is
   not a time.
3. **Traversal log, both ways.** One row per walk driven: `python3 -m rerouting.history trips.db trips.csv`.

Details: [on the robot](docs/on-the-robot.md).

## Layout

```
rerouting/     the algorithm, no ROS: map, log and averages, route choice
ros/           the ROS 2 node, one launch file, checks on the real Route Server
experiments/   pretend trips on the real map: every way of choosing meets the same crowds
sumo/          the file format for people on the walks
config/        every number, one file
results/       what the runs printed, all four rounds
tests/         fast tests; every fault found so far has one
docs/          the pages above
```

## Licence

Code: Apache-2.0. The campus map is made from OpenStreetMap data, © OpenStreetMap contributors, ODbL 1.0; it stays in the
robot's repo. The drawing above is made from it.
