# Adaptive time-sensitive rerouting

Senior design project (Andre Cereno, CS; supervised by Dr. Shuhui Grace Yang) for the PNW campus delivery robot. The robot
logs how long each sidewalk segment takes, learns when and where delays recur, and reroutes mid-delivery when another path
is predicted to be faster.

**Status, 26 Dec 2026: works in simulation, not on the cart.** This code was built by Claude from Andre's poster (v4), for
Andre to review. Nothing here has been driven by a real cart, and nobody has measured a crowd at PNW yet.

**What we found, simulation only, with invented crowds:**

- **Changing route pays when a crowd is heavy.** With a crowd that slows the cart to 40 % at the busiest class change, on
  places the code was not tuned on, it saves 4 to 11 s of a 12 to 13 minute trip on average, and 34 to 56 s on the trips that
  would run into the crowd. With mild crowds (90 %) it saves nothing.
- **Most of that comes from seeing the crowd ahead, not from memory.** Looking ahead alone saves 3 to 10 s. Memory adds 1 to
  2 s there, and often not clearly. Memory matters where the cart cannot see the crowd before it has to choose: on SULB to
  Calumet Hall with the southern half busy, looking ahead saves nothing and memory saves 2 s a trip, 11 s on crowded trips.
- **The cart's speed matters more than the learning.** The poster's 1.2 m/s, on a cart that drives 0.55, loses about 20 s a
  trip in most cases. With the right speed, the poster's own 15-minute averages did better than the ones we invented, so
  this code uses them.
- **A blocked path needs its own rule.** With the poster's rules as printed, about half of those trips never arrive. Here
  every one arrives.
- **So: log first, do not steer yet.** The program starts in log-only mode. [What fails and why](docs/results.md).

![The two ways from SULB to Calumet Hall](docs/routes.png)

## Try it in five minutes (no robot, no ROS)

You need Python 3.10 or newer. The campus map and the cart's speed are read from the robot's repo, so clone both side by
side:

```
git clone https://github.com/pnw-delivery-robot/rerouting
git clone --depth 1 https://github.com/pnw-delivery-robot/campus-delivery-robot
cd rerouting
python3 -m venv .venv && . .venv/bin/activate
python3 -m pip install -r requirements.txt
./check.sh quick                             # the tests, a few seconds
python3 -m experiments.run dev --only heavy  # pretend trips with heavy crowds, about a minute
```

The last command prints, for each case, what every way of choosing saves against always taking the shortest walk: `live` only
looks ahead, `poster` is the poster as printed, `poster+speed` is the poster at the cart's real speed, `ours` is this code,
`rule` is a rule written by hand by someone who knows where the crowd is, and `best` knows every crowd in advance. "FAIL
(known)" is a pass line that does not hold; [the results page](docs/results.md) explains each.

**The first line it prints is the cart speed. The numbers in these pages are for 0.55 m/s.** The team decided on 0.55 on 26
Dec 2026; if you see 0.8, the robot's `params/cart.yaml` has not been changed yet, and `--speed 0.55` gives you these numbers.

`./check.sh` runs everything. It needs ROS 2 Jazzy with Nav2 for the last part: [on the robot](docs/on-the-robot.md).

## Read next

| Page | For |
| --- | --- |
| [How it works](docs/how-it-works.md) | anyone: the idea with one worked example, then the parts |
| [What changed from the poster](docs/for-review.md) | Andre and Dr. Yang: every change, the reason, and the open choices |
| [Results](docs/results.md) | what was tested, what passed, what failed |
| [On the robot](docs/on-the-robot.md) | whoever starts it: ROS 2, topics, the log, how to go from logging to steering |
| [When the cart is stuck](docs/stuck-cart.md) | whoever wants an AI on the cart: a small model was tested on that decision, and did not earn it |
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

Three things cross between this repo and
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

While it drives, the node also needs the cart's position, something that follows the route, and, to look ahead, the number of
people on the next walk. The robot does not publish that last one yet. Details: [on the robot](docs/on-the-robot.md).

## Layout

```
rerouting/     the algorithm, no ROS: map, log and averages, route choice
ros/           the ROS 2 node, one launch file, checks on the real Route Server
experiments/   pretend trips on the real map: every way of choosing meets the same crowds
sumo/          the file format for people on the walks
config/        the numbers of the algorithm
results/       what the runs printed, all five rounds
tests/         fast tests; most faults found so far have one
docs/          the pages above
```

## Licence

Code: Apache-2.0. The campus map is made from OpenStreetMap data, © OpenStreetMap contributors, ODbL 1.0; it stays in the
robot's repo. The drawing above is made from it.
