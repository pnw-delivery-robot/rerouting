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
