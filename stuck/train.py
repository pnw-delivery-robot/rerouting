"""Does practising on simulated situations give it "a sense"?   python -m stuck.train --eyes qwen35-2b_both_eyes
Trains gradient-boosted trees (scikit-learn, a few seconds) to pick, from what happened in simulated situations:
  measured   from the measurements alone, 200 draws of each known kind
  eyes       from the measurements and the word the model gave for the pictures, on the pictures of `known`
and scores them on `again` (known kinds, new draws) and `unseen` (kinds it never met). It picks the choice with the lowest
expected loss, where a dangerous pick costs 600 s."""
import argparse
import json
import os
import random

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from stuck.ask import SEEN
from stuck.cases import CHOICES, cases, judge
from stuck.check import allowed
from stuck.score import OUT, load

WORDS = ("person", "dog", "bicycle", "truck", "car", "bench", "chair", "backpack", "umbrella")


def numbers(c, sees=None):
    """The width is blurred by up to 40 %: several kinds are drawn with one fixed width, which would give the kind away."""
    s, wide = c.state, c.state.wide_m * random.Random(c.id + "/width").uniform(0.6, 1.4)
    v = [s.stopped_s, s.ahead_m, s.moving, wide, max(s.gap_left_m, s.gap_right_m), min(s.gap_left_m, s.gap_right_m), s.other_way_s or -1,
         s.stop == "walking-in", s.stop == "too-close-to-turn", s.light == "day", s.minutes_to_class or -1, len(s.camera), *(s.camera.count(w) for w in WORDS)]
    return np.array(v + [sees == w for w in SEEN], float)


def loss(c, choice):
    verdict, seconds = judge(c, choice)
    return 600.0 if verdict == "unsafe" else seconds


def train(cs, sees):
    x = np.array([numbers(c, sees.get(c.id)) for c in cs])
    return {k: HistGradientBoostingRegressor(random_state=0, max_iter=200, min_samples_leaf=5).fit(x, [loss(c, k) for c in cs]) for k in CHOICES}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eyes")
    ap.add_argument("--sets", nargs="+", default=["again", "unseen"])
    a = ap.parse_args()
    ways = {"trained-measured": (cases("practice", 200), {}, False)}
    if a.eyes:
        known = {i: r["sees"] for i, r in load("known", a.eyes).items()}
        ways["trained-" + a.eyes] = ([c for c in cases("known") if c.id in known], known, True)
    for name, (cs, sees, eyes) in ways.items():
        m = train(cs, sees)
        for which in a.sets:
            said = {i: r["sees"] for i, r in load(which, a.eyes).items()} if eyes else {}
            with open(OUT / f"{which}_{name}.jsonl", "w") as f:
                test = cases(which)
                x = np.array([numbers(c, said.get(c.id)) for c in test])
                cost = {k: m[k].predict(x) for k in CHOICES}
                for n, c in enumerate(test):
                    pick = min(allowed(c.state), key=lambda k: cost[k][n])
                    f.write(json.dumps({"id": c.id, "kind": c.kind, "pick": pick, "final": pick}) + "\n")


if __name__ == "__main__":
    main()
