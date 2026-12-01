# Adaptive time-sensitive rerouting

Senior design project (Andre Cereno, CS; supervised by Dr. Shuhui Grace Yang) for the PNW campus delivery
robot. The robot logs how long each sidewalk segment takes, learns when and where delays recur, and
reroutes mid-delivery when another path is predicted to be faster.

## Plan (from the poster, v4)

| Step | What | Status |
| --- | --- | --- |
| 1 | Trip logger: edge, time bin, predicted and actual duration | prototype (Python, synthetic graph) |
| 2 | Delay predictor `PredictTime(e, t)`: history per 15-min bin, shrunk toward length / v_nominal (k = 5) | prototype |
| 3 | Cost update: predicted times become edge costs in the Nav2 Route Server | interface verified on the robot side |
| 4 | Reroute check `AdaptiveDelivery`: switch when time saved > τ = 10 s, 120 s backtrack penalty | prototype |
| 5 | SUMO + TraCI with the real PNW campus map, recurring and sudden delays | next |

## The contract with the robot

Only three things cross between this repo and
[campus-delivery-robot](https://github.com/pnw-delivery-robot/campus-delivery-robot):

1. **Route graph**: `cart_navigation/graphs/pnw_hammond.geojson` in the robot repo (Nav2 Route Server
   GeoJSON, generated from OpenStreetMap; 277 nodes, 662 directed edges; SULB → Calumet Hall is 276 m).
   Node and edge ids are stable for a given map snapshot.
2. **Edge costs, this repo → robot**: ROS 2 service `/route_server/DynamicEdgesScorer/adjust_edges`
   (`nav2_msgs/srv/DynamicEdges`), `adjust_edges: [{edgeid, cost}]`, cost = predicted seconds.
3. **Traversal log, robot → this repo**: per edge: id, entry/exit time, time bin, predicted and actual
   duration, pedestrian count, stops.

Details and the verified service names: the robot repo's wiki page *Routing Interface*.

## Open item

The prototype uses `v_nominal = 1.2 m/s`; the cart's planned service speed is 1.0 m/s
(`params/cart.yaml`). Read it from the robot's params instead of hard-coding either.

## Layout (suggested)

```
rerouting/            Python package: logger, predictor, reroute check
sumo/                 SUMO network built from the same OSM extract, TraCI scenarios
ros/                  thin ROS 2 node: reads the traversal log, calls adjust_edges
experiments/          matched-trip evaluations (static vs adaptive), results as CSV + plots
```

License: Apache-2.0.
