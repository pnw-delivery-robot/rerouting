"""python -m stuck.score known [--kinds]     a table of everyone who answered that set"""
import argparse
import json
import math
import statistics as st
from collections import defaultdict
from pathlib import Path

from experiments.run import interval
from stuck.cases import cases, judge
from stuck.check import allowed, checked
from stuck.rules import with_eyes

OUT = Path(__file__).resolve().parent / "results/answers"


def load(which, who):
    """The saved answers. Where a model only said what it saw, the rules are applied here, so they can change without asking again."""
    rows = [json.loads(x) for x in (OUT / f"{which}_{who}.jsonl").read_text().splitlines()]
    if rows and "sees" in rows[0]:
        state = {c.id: c.state for c in cases(which)}
        for r in rows:
            s = state[r["id"]]
            r["final"] = checked(s, with_eyes(s, allowed(s), r["sees"], r.get("chance")))
    return {r["id"]: r for r in rows}


def verdicts(cs, answers):
    """id -> (verdict, seconds, pick)"""
    return {c.id: (*judge(c, p), p) for c in cs if c.id in answers
            for p in [answers[c.id]["final"]]}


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
    ap.add_argument("--kinds", action="store_true")
    ap.add_argument("--each", type=int, help="only the first N draws of each kind, to compare with a model that was asked only those")
    a = ap.parse_args()
    cs = cases(a.which, a.each)
    who = sorted(p.stem[len(a.which) + 1:] for p in OUT.glob(f"{a.which}_*.jsonl"))
    v = {w: verdicts(cs, load(a.which, w)) for w in who}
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
