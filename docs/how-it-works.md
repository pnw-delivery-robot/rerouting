# How it works

## The idea

The cart drives the same campus every day. Say that at 10:50 on a Tuesday the walk past the middle of campus is full,
and at 10:20 it is empty. (Nobody has measured it. That is step one.) A map only knows metres. So we let the cart remember how long each walk **really** took, by time of day, and choose
its route with that memory.

## One example, with numbers

The cart drives 0.55 m/s. From SULB to Calumet Hall the shortest way is 326 m, so 592 s. The way round is 416 m: 164 s more.

1. **Log.** On a Tuesday at 10:47 the cart enters the 84 m walk in the southern part. Plain driving takes 153 s. It takes
   353 s, because the walk is full. The log gets a row: this walk, Tuesday 10:47, 200 extra seconds.
2. **Average.** That row goes into one box: *this walk, Monday to Thursday, 10:45 to 11:00*. After 10 such trips, all
   in this box, the average is 200 s. We trust it with weight n / (n + 5) = 10 / 15, so the prediction is 133 extra seconds. With no trips it is 0.
   With one trip it is 33 s: one bad day does not change the route.
3. **Choose.** Before a trip, every walk costs *plain seconds + predicted extra seconds at the time the cart would get
   there*. The neighbouring short walks are slow then too, and together they pass 164 s: the cart takes the way round. At
   10:20 the same walk is in another box, with nothing in it: the cart takes the shortest way.
4. **Look.** At each junction the cart also counts the people it sees on the next walk. If that is worse than the memory
   says, it uses what it sees. It changes route only if that saves more than 10 s.

```mermaid
flowchart LR
  A[Drive a walk] --> B[Log: where, when, how long]
  B --> C[Average per walk<br/>and 15-minute slot]
  C --> D[Extra seconds per walk]
  E[People seen ahead] --> D
  D --> F[Nav2 Route Server:<br/>quickest route]
  F --> A
```

**This takes many trips.** A box is one walk and one quarter of an hour. At five trips a day, spread over the day, ten trips in
one box take about three months. If the cart always leaves at the same time, two and a half weeks.

## Three things that are easy to get wrong

**The speed.** A walk the cart never tried has no log. It is judged at the speed we *think* the cart drives. If that number is
too fast, every untried way looks quicker than it is, and a thousand more trips on the usual way never correct it, because
they say nothing about the other one. Averaging does not solve this by itself. So the pace is measured over **all** walks
together (the middle value of the last 300 without a stop or people in sight) and used for all of them, driven or not.
Until there are 30, it is the robot's `service_speed`. If the log says something far from that number, the program does not
believe it and asks a person to check: most trips may have been driven in crowds, or the number is wrong.

**A blocked walk.** Nobody knows how long a blockage lasts. The cart waits about as long as going round would cost, at most
120 s, then turns back. It marks the walk closed for 20 minutes, or it would drive straight back to it. If it is blocked in
front and behind, or there is no way round, it stops and calls the person next to it.

**Going back and forth.** The first turn back on a trip is free to happen. A second one has to save 120 s more. There are at
most 3 route changes a trip, not counting a detour round a block.

## The parts

| File | What it does |
| --- | --- |
| `rerouting/robot.py` | finds the robot's map and speed. Stops with a clear message if they are missing |
| `rerouting/campus.py` | the map: junctions, walks, the quickest route (Dijkstra, with costs that depend on arrival time) |
| `rerouting/history.py` | the trip log, the averages, the cart's real pace |
| `rerouting/crowd.py` | people seen ahead → extra seconds |
| `rerouting/router.py` | which way, when to change, when to stop waiting |
| `rerouting/poster.py` | the poster exactly as printed, kept to compare against |
| `config/reroute.yaml` | the numbers of the algorithm, with the reason for each |
| `ros/rerouting_node.py` | connects the above to Nav2. It decides nothing itself |

## Words

**Walk**: a stretch of path between two junctions, both directions together. **Link** or **edge**: one direction of it.
**Slot**: 15 minutes of the day. **Route Server**: the part of Nav2 that finds a route on a graph and keeps track of it.
**Log-only**: the cart drives the shortest way, writes the log, and says what it would have done.
