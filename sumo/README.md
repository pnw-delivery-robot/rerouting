# People on the walks: the file SUMO (or a person with a phone) gives us

The rerouting needs one thing from a crowd simulation: **how many people are on each walk, by time of day.** It does not
care how the number was made. The campus crowd model itself is built in `campus-delivery-robot`, not here.

One CSV file, one row per walk and time slot:

| Column | What | Example |
| --- | --- | --- |
| `weekday` | 0 is Monday | `1` |
| `run` | 1, 2, 3 ...: one per random seed, so days differ. For a count by hand: one per visit | `3` |
| `minute_from`, `minute_to` | minutes after midnight; five-minute slots are best | `645`, `650` |
| `x1`, `y1`, `x2`, `y2` | the two ends of the walk, in the campus map's metres | |
| `people` | the average number on the walk during the slot, both directions | `6.5` |
| `free_width_m` | how much of the walk's width people can use | `2.0` |
| `metres` | optional: the walk's length. Five pairs of junctions are joined by two walks; this tells them apart | `84.0` |

Lines that start with `#` are skipped. Walks and slots that are not in the file count as empty. Walks are named by their
two ends, never by id: ids change every time the map is corrected.

**From SUMO.** Export where everybody is once a second, then count:

```
sumo -c campus.sumocfg --fcd-output monday_1.fcd.xml
python -m experiments.from_sumo --weekday 0 --run 1 --begin 420 --header monday_1.fcd.xml > people.csv
```

**Then see whether rerouting would help on those crowds:** `python -m experiments.run people --file people.csv`.
Give it 3 or more runs per weekday: it learns on some and is scored on others.

People become seconds through one curve (`rerouting/crowd.py`), taken from a simulated robot in a 5 m wide corridor. It is
not measured on our cart, and it is the weakest link in this chain. `example_people.csv` is **invented** and only shows
the format.
