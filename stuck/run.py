"""Score rules and models on the same situations.   python -m stuck.run known --pics DIR --who plain careful always_call
    python -m stuck.run known --pics DIR --who qwen35-2b --url http://127.0.0.1:8091 [--look both|now|before|none] [--eyes] [--each N]
Answers go to stuck/results/answers/<set>_<who>_<look>.jsonl, one line a case, and are not asked twice."""
import argparse
import json
from pathlib import Path

from stuck import rules
from stuck.ask import ask, look
from stuck.cases import cases
from stuck.check import allowed, checked

OUT = Path(__file__).resolve().parent / "results/answers"
LOOK = {"both": ("before", "now"), "now": ("now",), "before": ("before",), "none": ()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which")
    ap.add_argument("--pics")
    ap.add_argument("--who", nargs="+", required=True)
    ap.add_argument("--url", default="http://127.0.0.1:8091")
    ap.add_argument("--look", default="both", choices=LOOK)
    ap.add_argument("--eyes", action="store_true", help="the model only says what it sees, rules.with_eyes decides")
    ap.add_argument("--each", type=int)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    todo = cases(a.which, a.each)
    for who in a.who:
        rule = getattr(rules, who, None)
        f = OUT / f"{a.which}_{who}{'' if rule else '_' + a.look + '_eyes' * a.eyes}{a.tag}.jsonl"
        have = {json.loads(x)["id"] for x in f.read_text().splitlines()} if f.exists() else set()
        with open(f, "a") as out:
            for c in todo:
                if c.id in have:
                    continue
                ok = allowed(c.state)
                if rule:
                    r = {"pick": rule(c.state, ok)}
                elif a.eyes:
                    r = look([f"{a.pics}/{c.id}_{n}.jpg" for n in LOOK[a.look]], a.url)
                    r["pick"] = rules.with_eyes(c.state, ok, r["sees"], r.get("chance"))
                else:
                    r = ask(c.state, ok, [f"{a.pics}/{c.id}_{n}.jpg" for n in LOOK[a.look]], a.url)
                if "error" in r and not have:                 # nothing answered yet: the server is wrong, not the model
                    raise SystemExit(f"no answer from {a.url}: {r['error']}")
                have.add(c.id)
                r["final"] = checked(c.state, r["pick"])
                out.write(json.dumps({"id": c.id, "kind": c.kind, **r}) + "\n")
                out.flush()


if __name__ == "__main__":
    main()
