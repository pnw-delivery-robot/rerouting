# Results

**Simulation only.** The map and the class times are real. The crowds are invented: where they stand, how big they are and
how much they slow the cart. A number here says "if a crowd like this exists, this is what happens", never "PNW is like this".

## How it was tested

The same pretend trips, with the same crowds and the same bad luck, are driven by seven ways of choosing. In the printed
results they are called:

`fixed` always the shortest walk · `live` only what the cart sees on the next walk, no memory · `poster` as printed ·
`poster+speed` the poster with only its speed corrected · `ours` this code · `rule` written by hand by someone who knows where
and when the crowd is · `best` knows every crowd in advance.

**Heavy** means the crowd slows the cart to 40 % of its speed at the busiest class change of the week, less at smaller ones.
**Mild** means 90 %. The cart first makes 400 practice trips, five each weekday, so 16 weeks, and is then scored on 200 more.

[The pass lines](../experiments/PASS_LINES.md) were written before the runs. `dev` is SULB to Calumet Hall, used for choosing.
`final` is other places on campus, other crowds and other seeds, run once per round. 20 seeds each. A range in brackets is a
95 % interval over seeds. **One caution:** the third round's `final` result is what sent us back to the poster's averages. The
places and crowds were drawn anew after that, but in the same way, so `final` is not perfectly unseen.

## The last round, at 0.55 m/s

| Set | Pass lines that hold | Without the easy "no flapping" lines |
| --- | --- | --- |
| `dev`, SULB to Calumet Hall | 44 of 48 | 24 of 28 |
| `final`, other places | 39 of 44 | **21 of 26** |
| `dev` at 0.80 m/s, the old speed | 43 of 48 | |
| real Route Server: same route as our planner | 200 of 200 | |
| pretend drives on the real Route Server | 13 of 13 | |

Seconds saved a trip against always taking the shortest walk. Other places than the code was tuned on:

| Case | Trip | Poster as printed | Poster, right speed | Looking ahead only | This code | Best possible |
| --- | --- | --- | --- | --- | --- | --- |
| heavy crowd | 764 s | -12.0 | +12.2 | +9.8 | **+11.4** (5.2 to 17.6) | +13.7 |
| heavy crowd, other places | 734 s | -22.1 | +6.7 | +3.1 | **+4.1** (0.3 to 7.9) | +9.3 |
| mild crowd | 768 s | -31.7 | +0.8 | -0.2 | -0.1 | +1.0 |
| no crowd | 664 s | -19.5 | +0.6 | -0.3 | -0.3 | +0.7 |
| a walk blocked for good: trips that never arrive | | 559 of 1,200 | 646 of 1,200 | 0 | **0 of 1,200** | 0 |

![Seconds saved per trip on other places](savings.png)

On SULB to Calumet Hall:

| Case | Trip | Poster as printed | Poster, right speed | Looking ahead only | This code | Best possible |
| --- | --- | --- | --- | --- | --- | --- |
| heavy crowd on the southern part (way round: +164 s) | 627 s | -17.9 | +3.0 | -0.0 | **+2.1** (1.3 to 3.0) | +10.3 |
| the same, after 1,500 trips | 627 s | -1.5 | +5.6 | -0.3 | **+4.2** | +11.5 |
| heavy crowd on the northern 80 m (way round: +63 s) | 615 s | -11.3 | +11.8 | +11.6 | **+11.6** (10.5 to 12.7) | +12.1 |
| the first 30 trips, southern crowd | 627 s | -3.9 | +0.1 | -0.3 | -0.3 | +11.1 |

**How to read this.** Where the cart can see the crowd from the junction where it must choose, it needs no memory. Where the
choice comes long before the crowd, as in the south, only memory helps, and it learns slowly. It starts to pay there when the
crowd slows the cart to about 40 % (`results/sweep.txt`).

## What does not hold

| Line | What happened | What it means |
| --- | --- | --- |
| memory beats looking ahead only, in 4 of 6 heavy cases on `final` | +0.2 to +1.6 s, but the interval includes zero | the part that learns is worth little where the cart can see the crowd in time |
| the same, northern crowd on `dev` | -0.0 s | same |
| saves time, and memory helps, with a crowd 5 minutes later than the slots, on `dev` | -0.0 s | a crowd that lies across two slots is blurred |
| at most twice the best time plus 30 s, blocked walk | worst trip 157 s over on `dev`, 249 s on `final` | it waits, then goes back; it cannot know that the block is for good |

## The five rounds, and what each one taught

1. **Old map, made-up class times.** Our own averages (minutes before and after a class start) saved 10 s of 454.
2. **New map, real class times.** The same code saved nothing with the southern crowd. At PNW, 11:00 moves fifteen times as
   many classes as 08:00, and one average for both is wrong for both.
3. **One fix** (learn the size of each class change): +1.6 s. But on other places the poster with only its speed corrected did
   better in 12 of 13 crowd cases.
4. **Back to the poster's 15-minute slots**, keeping our rules for blocked walks and our way of measuring the speed. The
   cart's speed changed from 0.80 to 0.55 m/s at the same time.
5. **Two fresh reviewers** ran it from these pages and attacked the code. They found faults in the node (a badly written
   message could end it), in what it learned after a change of speed, and sentences here that promised too much. Fixed, and
   everything was run again. This is the code you see.

All printed results are in `results/`, also of the rounds that failed.

## Class times

PNW's public class search, Spring 2027, read on 25 Dec 2026: 240 sections meet Monday and Wednesday, 214 Tuesday and
Thursday. Nearly all start at 8:00, 9:30, 11:00, 12:30, 14:00, 15:30 or 17:00 and last 75 minutes, so there are 15 minutes
between them. Friday has 18. Sections that meet on one weekday only were read for Monday (109) and Friday, not for the other
days. The rerouting never reads these times. Only the pretend crowds do.

## Not tested, and what is unreal in the tests

- A real cart, a real crowd, a Nav2 controller that follows the route, the Jetson or the Raspberry Pi, rain, snow, darkness.
- Crowds from SUMO. The reader was tried on the output of SUMO 1.29 with 100 people on the southern walks and counted them
  right. The campus crowd model itself is not finished.
- Looking ahead is given people on the whole next walk, with some error. The robot does not publish that yet.
- When a stop is within 8 m of a junction, the pretend cart knows how long it will last. Every way of choosing gets this; it
  helps the poster most.
- How people slow the cart comes from one paper about a simulated robot in a corridor (`rerouting/crowd.py`).

## Do it again

```
./check.sh            # everything but the final set, about 25 minutes on 4 cores
./check.sh final      # the final set too
python3 -m experiments.run dev --speed 0.8
python3 -m experiments.sweep          # how slow must a crowd be before this pays?
```

These numbers use the campus map with fingerprint 245b1457 (`campus-delivery-robot` commit cf21e28 and later) and 0.55 m/s,
which was not yet in that repo's `params/cart.yaml` when they were made. Each run prints both on its first line. A new map gives
other numbers. Runs write to `runs/`; `--save` writes to `results/`, which these pages quote.
