# Pass lines, written before the runs

Everything here is **simulation only**, on the real campus graph. The question: does learned rerouting beat a fixed route?

Compared on exactly the same trips: the fixed shortest route; "live only" (what the cart sees now, no memory); the poster
as printed; the poster with only its speed corrected to 0.8 m/s; ours; a hand-written class-change rule; perfect hindsight.

## The lines, for ours, against the fixed route unless said

1. No crowds: loses at most 1 s a trip.
2. Mild crowds (10 % slower): loses at most 2 s a trip.
3. Heavy class-change crowd with a real way round, after 400 trips: saves time, 95 % interval above zero.
4. The theory itself: in line 3's case it also beats "live only", 95 % interval above zero.
5. First 30 trips: loses at most 2 s a trip.
6. New term with other class times, first 50 trips: loses at most 5 s a trip.
7. Blocked path: always arrives when a way exists; never slower than twice the best possible plus 30 s.
8. No way round: never turns back.
9. Flapping: at most 2 route changes in 99 % of trips; never drives the same stretch 3 times.
10. One freak delay early, or wrong class times in the settings: loses at most 3 s a trip over the next 100 trips.
11. Nav2's real Route Server gives the same route as our planner in 200 of 200 random cases, and whole drives finish on it.
12. Crowd timing that matches nothing in the code (late, or starting with the class): still saves time and beats "live
    only", 95 % interval above zero.
13. Crowd on the way round too: loses at most 3 s. Crowd that disappears: at most 5 s over the next 100 trips. Two trips a
    week: at most 3 s.
14. The pretend cart sees only the walk it is about to enter, as the real node does.

`final` uses other start and goal pairs, other crowd places and other seeds. It is run once and never tuned on.

## Round 1, 25 Dec 2026

Lines 1 to 11 were written before the first run, 12 to 14 after three reviewers and before running them. Old map, invented
class times. Result: dev 39 of 43, final 36 of 39. The code was changed between runs; its history is in `docs/results.md`.

## Round 2, 26 Dec 2026: what changed before running

The algorithm and every number in `config/reroute.yaml` that it uses are **unchanged** from round 1. The inputs changed:

- the campus map of 25 Dec (`campus-delivery-robot` commit cf21e28): 285 points, new numbers;
- the real Spring 2027 class start times, instead of made-up ones; Fridays have no class change;
- the invented crowd now comes in the 15 minutes between classes (it was 10 before to 5 after), and is as big as the
  number of classes that change at that time; "crowd starts late" is now 10 before to 5 after;
- `final` uses new seeds (9700 and up), because round 1 had already used the old ones.

**The lines stay the same.** Real class changes are fewer than the made-up ones (7 a day, none on Friday), so we expect a
smaller saving per trip than in round 1.

## Round 3, 26 Dec 2026: why the gain vanished, and one fix

Round 2 (`results/round2/`): 11 of 43 lines failed. On SULB to Calumet Hall the learner saved nothing. The cause: it kept
one average for all class changes, and at PNW 11:00 moves fifteen times as many classes as 08:00. It predicted 86 s for
every change, where the pretend crowd cost 17 to 233 s and the way round costs 113 s, so it never left the main walk.

Two changes, chosen on dev cases only: the learner now also learns how big each class change is (`History.size`), and one
trip may teach up to 240 s instead of 120. The lines stay. One case is added, written before running it:

15. Crowd sizes that have nothing to do with the class counts: saves time and beats "live only", 95 % interval above zero.
    (The learner is never told the class counts, but the pretend crowd follows them, so this checks that it does not matter.)

Round 3 result (`results/round3/`): dev 41 of 46, final 39 of 42. But **the poster with nothing changed except its speed
saved more than our version in 12 of the 13 crowd cases of the final set.** Its 15-minute clock slots fit PNW exactly:
classes end 15 minutes before the next ones start, so a class change fills one slot. Our own averages (minutes around a
class start, size of the change, fading over 4 weeks) needed more trips to learn the same thing.

## Round 4, 26 Dec 2026: back to the poster's averages

Chosen on dev cases only, by comparing eight ways of averaging: the poster's 15-minute slots, k = 5, on extra seconds
instead of whole durations; Monday to Thursday together, Friday and the weekend apart; a half-life of one semester.
The class timetable, the phases and the size of each change are gone from the code. Kept from ours: the route change
rules, blocked walks, and one pace measured over all walks.

The cart's speed is now 0.55 m/s (it was 0.80), read from the robot's `params/cart.yaml`. Dev runs at both; `final` at the
robot's speed, on new seeds (9900 and up), once. "Wrong class times" and "no class times" are gone: nothing reads them.

Lines 1 to 9, 11 and 12 to 15 stay, and line 10 for the freak delay. Added before running:

16. The robot's speed number is 25 % too fast or too slow, no crowds: loses at most 1 s a trip.
17. It is 25 % too fast and the crowds are heavy: line 3 and line 4 still hold.

First dev run of round 4 at 0.55 m/s: 43 of 48. One number was then changed on dev cases, before `final`: the longest wait
at a block, 60 to 120 s. At 0.55 m/s going round takes longer (164 s more on the main route), so leaving after 60 s gave up
on stops that would have cleared. It costs 22 s on a truly blocked walk and gives back 0.9 s on every ordinary trip.

Round 4 result (`results/round4/`): dev 44 of 48, `final` 40 of 44.

## Round 5, 26 Dec 2026: two fresh reviewers, faults fixed, everything run again

One ran the package from its docs alone, one attacked the code. The route choice, the averages and the numbers in
`config/reroute.yaml` are unchanged. Changed: the pace is measured only on stretches without a stop or people in sight, and
is not believed when it is far from the robot's number; old trips are judged at the speed the cart had then; midnight. In
the experiments: this code no longer learns from crowds it only saw (the node never did); "trips that meet the crowd" uses
the cart's real arrival times; intervals use the right factor for any number of seeds.

The lines stay. `final` runs once more, on new seeds (10100 and up). Said openly: round 3's `final` result is why round 4
went back to the poster's averages, so the *kind* of places and crowds in `final` is no longer unseen, only the draws are.
