"""All thirteen pretend drives on the real Route Server, and what each one must do.   python ros/drives.py"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
has = lambda out, text: any(text in str(e) for e in out["events"])
CASES = {                                                      # case -> (what must happen, check)
    "quiet": ("arrives, no route change", lambda o: o["end"] == "arrived" and o["changes"] == 0),
    "learned": ("leaves by the way round because it learned the crowd", lambda o: o["end"] == "arrived" and not o["shortest"]),
    "blocked": ("waits, turns back, goes round, arrives", lambda o: o["end"] == "arrived" and has(o, "going round")
                and not has(o, "CALL")),
    "two_blocks": ("blocked in front and behind: calls the person", lambda o: has(o, "CALL ATTENDANT")),
    "crowd_ahead": ("sees a packed walk and turns off", lambda o: o["end"] == "arrived" and has(o, "faster way")),
    "log_only": ("drives the shortest walk, says what it would have done",
                 lambda o: o["end"] == "arrived" and o["shortest"] and o["changes"] == 0 and has(o, "would have gone")),
    "stop_and_go": ("a busy walk is not a block", lambda o: o["end"] == "arrived" and not has(o, "going round")),
    "estop": ("an emergency stop teaches nothing", lambda o: o["end"] == "arrived" and not has(o, "going round")),
    "position_lost": ("says so, does not turn back", lambda o: has(o, "position lost") and not has(o, "going round")),
    "beside_the_line": ("1.3 m beside the line is still on the route", lambda o: o["end"] == "arrived"),
    "new_goal": ("a new trip replaces the old one", lambda o: o["end"] == "arrived"),
    "server_restarts": ("a restarted server has lost the trip: says so and stops",
                        lambda o: o["end"] == "server gone" and has(o, "started again")),
    "server_dies": ("says so and stops", lambda o: o["end"] == "server gone"),
}


def main(which):
    (ROOT / "runs").mkdir(exist_ok=True)
    bad = 0
    for case in which or CASES:
        p = subprocess.run([sys.executable, str(ROOT / "ros/fake_drive.py"), case], capture_output=True, text=True)
        must, ok = CASES[case]
        try:
            out = json.loads(p.stdout)
            good = ok(out)
            (ROOT / f"runs/drive_{case}.json").write_text(json.dumps(out, indent=1))
            what = f"{out['end']} after {out['seconds']} s, {out['metres']} m, {out['changes']} route changes"
        except ValueError:
            good, what = False, "did not run: " + p.stderr[-300:]
        bad += not good
        print(f"{'PASS' if good else 'FAIL'}  {case:16s} {must}: {what}", flush=True)
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if main(sys.argv[1:]) else 0)
