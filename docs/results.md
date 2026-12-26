# Results

**Simulation only.** The map and the class times are real. The crowds are invented: where they stand, how big they are and
how much they slow the cart. A number here says "if a crowd like this exists, this is what happens", never "PNW is like this".

## How it was tested

The same pretend trips, with the same crowds and the same bad luck, are driven by six ways of choosing: always the shortest
walk; only what the cart sees now; the poster as printed; the poster with only its speed corrected; this code; and a rule
written by hand by someone who knows where the crowd is. A seventh, "best possible", knows every crowd in advance.

[The pass lines](../experiments/PASS_LINES.md) were written before the runs. `dev` is the main route, used for choosing.
`final` is other places on campus, other crowds and other seeds, run once at the end and never used for choosing. 20 seeds
each. A range in brackets is a 95 % interval over seeds.

## The last round, at 0.55 m/s

| Set | Pass lines that hold |
| --- | --- |
| `dev`, SULB to Calumet Hall | 44 of 48 |
| `final`, unseen places | **40 of 44** |
| `dev` at 0.80 m/s, the old speed | 43 of 48 |
| real Route Server: same route as our planner | 200 of 200 |
| pretend drives on the real Route Server | 12 of 12 |

![Seconds saved per trip on unseen places](savings.png)

Seconds saved a trip against the shortest walk, unseen places:

| Case | Trip | Poster as printed | Poster, right speed | This code | Best possible |
| --- | --- | --- | --- | --- | --- |
| heavy crowd on one part of the route | 785 s | -17.2 | +8.1 | **+7.4** (3.6 to 11.2) | +10.5 |
| the same, other places and crowds | 783 s | -21.0 | +7.4 | **+6.6** (2.4 to 10.8) | +9.1 |
| mild crowds | 692 s | -22.9 | +0.6 | -0.3 (-0.8 to 0.2) | +0.8 |
| no crowds | 736 s | -32.2 | +0.2 | -0.6 (-1.5 to 0.3) | +0.4 |
| a walk is blocked for good: trips that never arrive | | 536 of 1,200 | 603 of 1,200 | **0 of 1,200** | 0 |

On the main route the gain is smaller: +2.2 s of a 627 s trip with a heavy crowd in the south, because the way round costs
164 s. After 1,500 trips it is +4.2 s. It starts to pay when the crowd slows the cart to about 40 % of its speed
(`results/sweep.txt`).

In the picture, "south" and "north" are only names there: on unseen places the crowd stands on a random part of the route.

## What does not hold

| Line | What happened | What it means |
| --- | --- | --- |
| history beats live-only, crowd near the start | +0.1 s on dev; +1.9 s (-0.1 to 3.9) on final | a crowd the cart can already see needs no memory |
| history beats live-only, crowd 5 minutes later than the slots | -0.0 s on dev; +0.5 s (-0.2 to 1.2) on final | a crowd that straddles two slots is blurred |
| saves time, same case | -0.0 s on dev; holds on final | same |
| at most twice the best time plus 30 s, blocked walk | worst trip 157 to 160 s over | it waits, then goes back; it cannot know that the block is for good |
| speed number 25 % too fast, no crowds: loses at most 1 s | -2.5 s (-5.5 to 0.5) on final | not the learning: "live only" loses the same on those places, from going round stops that would have cleared |

## The four rounds, and what each one taught

1. **25 Dec, old map, made-up class times.** Our own averages (minutes before and after a class start) saved 10 s of 454.
2. **26 Dec, new map, real class times.** The same code saved **nothing** on the main route. At PNW, 11:00 moves fifteen times
   as many classes as 08:00, and one average for both is wrong for both.
3. **One fix** (learn the size of each class change): +1.6 s. But on unseen places the poster with only its speed corrected
   did better in 12 of 13 crowd cases.
4. **Back to the poster's 15-minute slots**, keeping our rules for blocked walks and our way of measuring the speed. The
   cart's speed changed from 0.80 to 0.55 m/s at the same time. This is the code you see.

All printed results are in `results/`, also of the rounds that failed. Round 4's `final` was run before three small later
edits that do not change a route: a flag that says "no way round", safer writing of the server's map file, and texts.

## Class times

PNW's public class search, Spring 2027, read on 25 Dec 2026: 240 sections meet Monday and Wednesday, 214 Tuesday and
Thursday. Nearly all start at 8:00, 9:30, 11:00, 12:30, 14:00, 15:30 or 17:00 and last 75 minutes, so there are 15 minutes
between them. Friday has 18. Sections that meet on one weekday only were read for Monday (109) and Friday, not for the other
days. The rerouting never reads these times. Only the pretend crowds do.

## Not tested

A real cart. A real crowd. A Nav2 controller that follows the route. The Jetson or the Raspberry Pi. Crowds from SUMO: the
reader works on SUMO's real output, but the campus crowd model is not finished. Rain, snow, darkness. Whether 15 minutes of
waiting is better than driving round.

## Do it again

```
./check.sh            # everything but the unseen set, about 25 minutes on 4 cores
./check.sh final      # the unseen set too
python3 -m experiments.run dev --speed 0.8
python3 -m experiments.sweep          # how slow must a crowd be before this pays?
```

These numbers use the campus map of 25 Dec 2026 (`campus-delivery-robot` commit cf21e28, fingerprint 245b1457) and
0.55 m/s. Each run prints the map's fingerprint and the speed on its first line. A new map gives other numbers.
