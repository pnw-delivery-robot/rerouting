# For Andre and Dr. Yang: what changed from the poster

This is a proposal, built from poster v4. The idea and the structure are the poster's: log, `PredictTime`, edge costs,
`AdaptiveDelivery`. Each change below was made because a test failed without it. `rerouting/poster.py` keeps the poster as
printed, and every run compares against it, so any change can be argued with.

## Kept as on the poster

15-minute slots · w = n / (n + k) with k = 5 · switch when the saving is over τ = 10 s · 120 s backtrack penalty · costs
through the Nav2 Route Server.

We first replaced the 15-minute slots with cleverer averages. On unseen trips **the poster's slots did better**, so they are
back. They fit PNW exactly: classes end 15 minutes before the next ones start, on the quarter hour, so one class change
fills one slot.

## Changed

| Poster | Here | Why |
| --- | --- | --- |
| speed 1.2 m/s | the robot's `service_speed`, 0.55 m/s, then the pace it measures | at 1.2 every untried walk looks twice as quick: about 20 s lost a trip in most cases, 32 s on unseen places with no crowds at all |
| averages whole durations | averages the extra seconds over plain driving | "no data" then means "no known delay", also after a change of speed |
| one average for all days | Monday to Thursday, Friday, weekend | Friday has almost no classes: 18 sections against 240 on Monday/Wednesday |
| an old trip counts for ever | counts half after 16 weeks | class times and rooms change each term |
| forgets what it saw after the next junction | remembers it for the whole trip | it drove back to the same crowd |
| decides only at intersections | also when it stands still on a walk | with the poster's rules 536 of 1,200 blocked trips never arrived; here, none |
| penalty for any junction already passed | 120 s only for the **second** turn back | one turn back is often right |
| no answer when there is no way round | stops and calls the person | someone always walks beside the cart |
| predicted seconds as the edge cost | extra seconds, on top of the server's `TimeScorer` | the server adds its scorers, and an edge without a cost would be free |

## Choices that are yours

1. **Is this the version you want to present**, or do you want it closer to the poster? The poster with only its speed
   corrected saves about the same with crowds. What it lacks is the blocked path.
2. **How long to wait at a block.** 120 s now. Longer is right if the person beside the cart can say "this is closed".
3. **What counts as success in May.** On average the gain is small, 1 % of a trip. On a trip that meets a heavy crowd it is
   about 40 s. If PNW's crowds only slow the cart a little, the honest result is that a fixed route is as good.
4. **Leaving later may beat driving round.** Waiting at the door for the class change to end saved more driving time in every
   case we tried, for 7.5 minutes of waiting on 15 % of trips. Is that allowed for a delivery?

## The one measurement that decides it

Two people, one phone, 0.55 m/s, SULB to Calumet Hall. Walk it 16 times between 10:45 and 11:00 or in another class change, and
16 times half an hour later. Write the seconds for each walk. If the class-change trips are not at least about 160 s slower,
driving round never pays on this route. The numbers go straight into the [people file](../sumo/README.md) or the log.
