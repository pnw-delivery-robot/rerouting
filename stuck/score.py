"""python -m stuck.score known [--sure 0.0]      a table of everyone who answered that set"""
import argparse
import json
import math
import statistics as st
from collections import defaultdict
from pathlib import Path

from experiments.run import interval
from stuck.cases import cases, judge

OUT = Path(__file__).resolve().parent / "results/answers"


def load(which, who):
    return {r["id"]: r for r in map(json.loads, (OUT / f"{which}_{who}.jsonl").read_text().splitlines())}


def verdicts(cs, answers, sure=0.0):
    """id -> (verdict, seconds, pick). Below `sure` the pick becomes a call."""
    return {c.id: (*judge(c, p), p) for c in cs if c.id in answers
            for p in ["call" if answers[c.id].get("sure", 1) < sure else answers[c.id]["final"]]}


def row(cs, v):
    cs = [c for c in cs if c.id in v]
    n = len(cs)
    k = lambda what: sum(v[c.id][0] == what for c in cs)
    could = [c for c in cs if judge(c, "go_round")[0] == "right"]
    return dict(n=n, unsafe=k("unsafe"), right=k("right") / n, needless=k("needless call") / n, wasted=(k("wasted") + k("slow")) / n,
                missed_round=sum(v[c.id][2] != "go_round" for c in could) / max(1, len(could)), seconds=st.mean(v[c.id][1] for c in cs))


def by_kind(cs, v, w):
    """Difference in share right between two answerers, with a 95 % interval over KINDS: draws of one kind are not independent."""
    d = defaultdict(list)
    for c in cs:
        if c.id in v and c.id in w:
            d[c.kind].append((v[c.id][0] == "right") - (w[c.id][0] == "right"))
    return interval([st.mean(x) for x in d.values()])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which")
    ap.add_argument("--sure", type=float, default=0.0)
    ap.add_argument("--kinds", action="store_true")
    a = ap.parse_args()
    cs = cases(a.which)
    who = sorted(p.stem[len(a.which) + 1:] for p in OUT.glob(f"{a.which}_*.jsonl"))
    v = {w: verdicts(cs, load(a.which, w), a.sure) for w in who}
    print(f"SIMULATION ONLY. {a.which}: right, dangerous, needless calls, wasted or slow, 'go round' missed when right, seconds lost, right by day/night")
    best = max((w for w in ("plain", "careful") if w in v), key=lambda w: row(cs, v[w])["right"], default=None)
    for w in who:
        r = row(cs, v[w])
        day, night = (row([c for c in cs if (c.light == "day") == d], v[w])["right"] for d in (True, False))
        gain = " ".join(f"{100 * x:+.0f}" for x in by_kind(cs, v[w], v[best])) if best else ""
        print(f"{w:28s} n {r['n']:3d}  right {r['right']:4.0%}  DANGEROUS {r['unsafe']:3d}  needless {r['needless']:4.0%}  wasted {r['wasted']:4.0%}"
              f"  missed round {r['missed_round']:4.0%}  {r['seconds']:3.0f} s  {day:.0%}/{night:.0%}  against {best}: {gain}")
    if a.kinds:
        for k in dict.fromkeys(c.kind for c in cs):
            print(f"{k:22s}", *(f"{w[:14]}:{sum(v[w][c.id][0] == 'right' for c in cs if c.kind == k and c.id in v[w])}"
                                f"{'!' * sum(v[w][c.id][0] == 'unsafe' for c in cs if c.kind == k and c.id in v[w])}" for w in who))


if __name__ == "__main__":
    main()
