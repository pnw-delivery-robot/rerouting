"""Fast checks, no ROS. Every failure found so far has a test here, named after what went wrong."""
import json
import math
import random
import re
from pathlib import Path

import pytest

from experiments.run import GRAPH, MAIN, Fixed, make, main_route, nearby
from experiments.world import World
from rerouting import robot
from rerouting.campus import Campus
from rerouting.crowd import extra_seconds, share_of_speed
from rerouting.history import History, TripLog
from rerouting.poster import Poster
from rerouting.router import Router
from rerouting.settings import load
from experiments.from_sumo import count
from experiments.people import Counted

C = Campus(GRAPH)
V = robot.service_speed()                                         # whatever the robot says today
A, B = MAIN
BASE = main_route(C, A, B)
FIRST, LONG, MID, SOUTH = BASE[0], BASE[1], BASE[3], BASE[7]      # by their place on the route: numbers change with the map
CORNER = C.end(FIRST)                                             # the first junction


def router(**over):
    s = load(**over)
    return Router(C, History(s), s)


# --- the graph -------------------------------------------------------------------------------------------------
def test_server_copy_has_no_empty_fields_and_small_unique_ids(tmp_path):
    pieces = C.write_for_route_server(tmp_path / "g.json")
    g = json.loads((tmp_path / "g.json").read_text())
    ids = [f["properties"]["id"] for f in g["features"]]
    assert len(ids) == len(set(ids)) and max(ids) < 65536
    assert "null" not in (tmp_path / "g.json").read_text()
    assert set(pieces) == set(C.links)


def test_server_copy_keeps_bends(tmp_path):
    """The server draws straight lines between junctions, so every bend has to be a junction."""
    pieces = C.write_for_route_server(tmp_path / "g.json")
    g = json.loads((tmp_path / "g.json").read_text())
    at = {f["properties"]["id"]: f["geometry"]["coordinates"] for f in g["features"] if f["geometry"]["type"] == "Point"}
    ends = {f["properties"]["id"]: (f["properties"]["startid"], f["properties"]["endid"]) for f in g["features"] if f["geometry"]["type"] != "Point"}
    for i, ps in pieces.items():
        assert sum(math.dist(at[ends[p][0]], at[ends[p][1]]) for p in ps) == pytest.approx(C.metres(i), abs=0.05)
        assert ends[ps[0]][0] == C.links[i][0] and ends[ps[-1]][1] == C.links[i][1]


def test_indoor_links_are_out():
    raw = json.loads(Path(GRAPH).read_text())
    indoor = {f["properties"]["id"] for f in raw["features"] if (f["properties"].get("metadata") or {}).get("indoor")}
    assert indoor and not indoor & set(C.links)


def test_small_map_used_by_the_experiments_gives_the_same_routes():
    small, rnd = nearby(C, A, B), random.Random(1)
    for _ in range(100):
        slow = {C.walk[i]: rnd.uniform(0, 80) for i in rnd.sample(BASE, 3)}
        cost = lambda i, _: C.metres(i) / V + slow.get(C.walk[i], 0)
        assert C.route(A, B, cost)[1] == pytest.approx(small.route(A, B, cost)[1])


# --- learning ----------------------------------------------------------------------------------------------------
def test_no_data_means_the_shortest_walk():
    assert router().start(A, B, 71, 900) == BASE


def test_plain_trips_never_pull_it_off_the_shortest_walk_but_do_with_the_posters_speed():
    ours, poster = router(), Poster(C)
    for n in range(20):
        for i in BASE:
            ours.h.learn(C.walk[i], 71, 900, 0.0)
            poster.learn(i, 900, C.metres(i) / V)
    assert ours.start(A, B, 71, 900) == BASE
    assert poster.start(A, B, 71, 900) != BASE                 # 1.2 m/s makes every walk it has not driven look fast


def test_people_to_seconds_only_grows():
    v = [share_of_speed(d / 20) for d in range(40)]
    assert v == sorted(v, reverse=True) and v[0] == 1 and v[-1] == 0.2
    assert extra_seconds(0, 8, 2, 80, V) == 0 and extra_seconds(8, 8, 2, 80, V) > 50


def test_one_freak_delay_does_not_move_the_route_but_a_habit_does():
    r = router()
    r.h.learn(C.walk[SOUTH], 70, 655, 240)
    assert r.start(A, B, 71, 650) == BASE
    for week in range(1, 9):
        r.h.learn(C.walk[SOUTH], 70 + 7 * week, 655, 240)
        r.h.learn(C.walk[SOUTH], 71 + 7 * week, 655, 240)
    assert r.start(A, B, 71 + 63, 645) != BASE
    assert r.start(A, B, 71 + 63, 700) == BASE                 # another slot
    assert r.start(A, B, 74 + 63, 645) == BASE                 # Friday


def test_an_old_term_fades():
    h, w = History(load()), C.walk[SOUTH]
    for n in range(10):
        h.learn(w, 70 + n % 4, 900, 100)
    assert h.extra(w, 73, 900) > 60 and h.extra(w, 73 + 2 * 364, 900) < 5


def row(walk, day, minute, extra, speed=None, **over):
    (x1, y1), (x2, y2) = C.ends(walk)
    m = C.metres(walk)
    return dict(dict(x1=x1, y1=y1, x2=x2, y2=y2, metres=m, service_mps=speed or V, day=day, minute=minute, actual_s=m / (speed or V) + extra,
                     stopped_s=0, complete=True, teaches=True), **over)


def test_averages_can_be_rebuilt_from_the_log(tmp_path):
    s, rnd, w = load(), random.Random(3), C.walk[SOUTH]
    h, log = History(s), TripLog(tmp_path / "t.db")
    for n in range(28):
        d, x = 70 + 7 * n, rnd.uniform(0, 90)
        h.learn(w, d, 655, x)
        log.add(**row(w, d, 655, x))
        log.add(**row(w, d, 655, 999, teaches=False))          # an E-stop teaches nothing
    h.learn(w, 266, 655, 77)
    log.add(**row(w, 266, 655, 0, complete=False, actual_s=5, stopped_s=77))     # turned back: only the wait counts
    assert TripLog(tmp_path / "t.db").rebuild(History(s), C).extra(w, 266, 655) == pytest.approx(h.extra(w, 266, 655))


@pytest.mark.parametrize("wrong", [1.25, 0.75])
def test_many_trips_on_one_way_do_not_make_an_untried_way_look_quick(wrong):
    """A path with many trips next to one never tried, and a speed number that is wrong. The poster with that number
    leaves the shortest walk for good when it is too fast; pooling the pace over all walks does not."""
    s = load(speed_mps=V * wrong)
    h, poster = History(s), Poster(C, v_nominal=V * wrong)
    for n in range(40):
        for i in BASE:
            real = C.metres(i) / V
            h.drove(C.metres(i), real)
            h.learn(C.walk[i], 70 + n % 4, 655, real - C.metres(i) / h.speed)
            poster.learn(i, 655, real)
    assert h.speed == pytest.approx(V)
    assert Router(C, h, s).start(A, B, 71, 650) == BASE
    assert (poster.start(A, B, 71, 650) != BASE) == (wrong > 1)


def test_a_speed_number_far_off_is_reported_not_believed():
    """Nine of ten logged trips in a heavy crowd, or a wrong number in params/cart.yaml: the log cannot tell which."""
    h = History(load())
    for n in range(100):
        h.drove(80, 80 / (V * (0.35 if n % 10 else 1)))
    assert h.speed == V and h.odd == pytest.approx(0.35 * V)


def test_a_new_cart_speed_does_not_make_old_trips_look_late():
    """The team changed 0.80 to 0.55. Trips from before must not turn into delays when the program starts again."""
    for before, after in ((0.55, 0.80), (0.80, 0.55)):
        log, s = TripLog(), load(speed_mps=after)
        for n in range(80):
            for i in BASE:
                log.add(**row(C.walk[i], 70 + n, 655, 0, before if n < 60 else after))
        h = log.rebuild(History(s), C)
        assert h.speed == pytest.approx(after)
        assert sum(h.extra(C.walk[i], 150, 655) for i in BASE) < 8


def test_rebuilding_gives_what_driving_gave():
    """The node learns while driving and starts again from its log. Both must say the same."""
    s, rnd = load(), random.Random(5)
    live, log = History(s), TripLog()
    for n in range(40):
        for i in BASE:
            w, x = C.walk[i], 60 if i == SOUTH and rnd.random() < 0.5 else 0
            r = row(w, 70 + n, 655, x, people=5 if x else 0)
            log.add(**r)
            if not x:
                live.drove(C.metres(i), r["actual_s"])
            live.learn(w, 70 + n, 655, r["actual_s"] - C.metres(i) / live.speed)
    again = log.rebuild(History(s), C)
    for i in BASE:
        assert again.extra(C.walk[i], 110, 655) == pytest.approx(live.extra(C.walk[i], 110, 655), abs=0.5)


def test_midnight_is_the_next_day():
    h, w = History(load()), C.walk[SOUTH]
    for week in range(8):
        h.learn(w, 7 * week + 4, 5, 200)                       # Friday, five past midnight
    assert h.extra(w, 59, 1445) == pytest.approx(h.extra(w, 60, 5), abs=1) and h.extra(w, 60, 5) > 80      # seen from Thursday evening
    r = router()
    r.start(A, B, 71, 1430)
    r.at_junction(A, 71, 1430)
    r.at_junction(CORNER, 71, 1431)
    assert r.stalled(LONG, 30, 600, 71, 1435)
    assert LONG not in r.start(A, B, 72, 5) and r.start(A, B, 72, 20) == BASE


def test_rows_from_the_future_teach_nothing():
    log = TripLog()
    log.add(**row(C.walk[SOUTH], 70 + 4000, 655, 200))
    assert not log.rebuild(History(load()), C, today=80).sums


# --- deciding ----------------------------------------------------------------------------------------------------
def blocked_world(walk, along):
    w = World(C, A, B, 1, V, events=0)
    t = w.trips(0, 1)[0]
    t.event = (walk, along, math.inf)
    return w, t


@pytest.mark.parametrize("link", [i for i in BASE if C.route(A, B, lambda k, _: None if C.walk[k] == C.walk[i] else C.metres(k))[0]])
@pytest.mark.parametrize("along", [0.02, 0.3, 0.7, 0.98])
def test_a_block_never_makes_it_shuttle(link, along):
    w, t = blocked_world(C.walk[link], along)
    secs, driven, changes = w.drive(t, make("ours", w, load())[0])
    assert secs < 1200 / V and changes <= 3 and max(map(driven.count, driven)) <= 2


def test_the_poster_does_shuttle():
    """Kept as evidence: it forgets the block as soon as it turns away."""
    lost = 0
    for link in BASE[1:-1]:
        w, t = blocked_world(C.walk[link], 0.02)
        lost += w.drive(t, Poster(C, v_nominal=V))[0] >= 3600
    assert lost > 0


def test_no_way_round_means_wait_and_say_so():
    r = router()
    r.start(A, B, 71, 900)
    r.at_junction(A, 71, 900)
    assert r.stalled(BASE[0], 5, 9999, 71, 900) is None and r.stuck


def test_waiting_with_a_way_round_does_not_call_the_person():
    """Found on the real server: it said "no way round" when it was only waiting before taking it."""
    r = router()
    r.start(A, B, 71, 900)
    r.at_junction(A, 71, 900)
    r.at_junction(CORNER, 71, 902)
    assert r.stalled(LONG, 30, 5, 71, 903) is None and not r.stuck


def test_a_small_saving_is_not_worth_a_change():
    r = router()
    r.start(A, B, 71, 900)
    detour, _ = C.route(A, B, lambda i, _: None if C.walk[i] == C.walk[MID] else C.metres(i))
    gap = (sum(map(C.metres, detour)) - sum(map(C.metres, BASE))) / V
    r.seen = {C.walk[MID]: gap + 9}
    assert r.at_junction(A, 71, 900) == BASE
    r.seen = {C.walk[MID]: gap + 11}
    assert r.at_junction(A, 71, 900) == detour


def test_turning_back_keeps_the_whole_new_route():
    """Found on the real server: arriving back at the junction was mistaken for progress along the new route."""
    r = router()
    r.start(A, B, 71, 900)
    r.at_junction(A, 71, 900)
    r.at_junction(CORNER, 71, 902)
    way = r.stalled(LONG, 30, 500, 71, 903)
    assert way[0] != LONG and C.links[way[0]][0] == CORNER
    assert r.at_junction(CORNER, 71, 904) == way


def test_fixed_route_is_really_fixed():
    f = Fixed(C, load())
    assert f.start(A, B, 71, 900) == BASE and f.stalled(BASE[1], 1, 1e9, 71, 900) is None


@pytest.mark.parametrize("seed", range(9000, 9020))
def test_a_crowd_never_makes_it_go_back_and_forth(seed, monkeypatch):
    """Found on the first held-out set: the same walk driven four times, six route changes on one trip."""
    import experiments.run as run
    monkeypatch.setattr(run, "POLICIES", ["ours"])
    r = run.one(("heldout", "few trips", run.scenarios("heldout")["few trips"], seed, V))
    assert max(r["ours/repeat"]) <= 2 and max(r["ours/changes"]) <= 4


def test_a_closed_walk_opens_again_and_outlives_the_trip():
    r = router()
    r.start(A, B, 71, 900)
    r.at_junction(A, 71, 900)
    r.at_junction(CORNER, 71, 901)
    assert r.stalled(LONG, 30, 600, 71, 903)
    assert LONG not in r.start(A, B, 71, 905)
    assert r.start(A, B, 71, 930) == BASE


def test_blocked_in_front_and_behind_is_a_job_for_a_person():
    """Found on the real server: the cart went back and forth between two blocks on one walk."""
    r = router()
    r.start(A, B, 71, 900)
    r.at_junction(A, 71, 900)
    r.at_junction(CORNER, 71, 901)
    assert r.stalled(LONG, 30, 600, 71, 903)
    assert r.stalled(C.twin[LONG], 20, 600, 71, 904) is None


# --- a corrected map ---------------------------------------------------------------------------------------------
def renumbered(tmp_path, move=0.0):
    """The same campus with every number changed, as happened on 24 and 25 December."""
    g = json.loads(Path(GRAPH).read_text())
    for f in g["features"]:
        p = f["properties"]
        for k in ("id", "startid", "endid"):
            if k in p:
                p[k] += 1000
        if f["geometry"]["type"] == "Point":
            f["geometry"]["coordinates"][0] += move
    (tmp_path / "new.geojson").write_text(json.dumps(g))
    return Campus(tmp_path / "new.geojson")


@pytest.mark.parametrize("move", [0.0, 1.5])
def test_what_it_learned_survives_a_renumbered_map(tmp_path, move):
    new, log = renumbered(tmp_path, move), TripLog()
    for week in range(8):
        for i in BASE:
            log.add(**row(C.walk[i], 7 * week + 1, 655, 90 if i == SOUTH else 0))
    h = log.rebuild(History(load()), new)
    assert log.lost == 0
    walk = new.walk_at(*C.ends(SOUTH))
    assert walk is not None and walk not in C.walk.values() and h.extra(walk, 57, 655) > 40
    assert sum(h.extra(w, 57, 655) > 5 for w in set(new.walk.values())) == 1


def test_a_walk_that_is_gone_from_the_map_teaches_nothing():
    log = TripLog()
    log.add(walk=1, x1=9e3, y1=9e3, x2=9.1e3, y2=9e3, day=1, minute=655, metres=100, actual_s=200, complete=True, teaches=True)
    assert not log.rebuild(History(load()), C).sums and log.lost == 1


def test_every_walk_is_found_by_its_own_ends():
    for w in set(C.walk.values()):
        got = C.walk_at(*C.ends(w), C.metres(w))
        assert {C.links[got][0], C.links[got][1]} == {C.links[w][0], C.links[w][1]}


# --- the robot's numbers and files -----------------------------------------------------------------------------------
def test_speed_is_read_from_the_robot(tmp_path, monkeypatch):
    (tmp_path / "cart.yaml").write_text("drivetrain: {service_speed: 0.65}\n")
    monkeypatch.setenv("CART_YAML", str(tmp_path / "cart.yaml"))
    assert load().speed_mps == 0.65


def test_no_robot_file_means_a_clear_stop_not_a_guess(tmp_path, monkeypatch):
    monkeypatch.setenv("CART_YAML", str(tmp_path / "nowhere.yaml"))
    with pytest.raises(SystemExit, match="Clone campus-delivery-robot"):
        load()
    (tmp_path / "cart.yaml").write_text("drivetrain: {}\n")
    monkeypatch.setenv("CART_YAML", str(tmp_path / "cart.yaml"))
    with pytest.raises(SystemExit, match="service_speed"):
        load()


def test_no_speed_is_written_into_the_code():
    """One source of truth: the robot's params/cart.yaml."""
    here = Path(__file__).resolve().parents[1]
    files = [*here.glob("rerouting/*.py"), *here.glob("ros/*"), *here.glob("config/*"), *here.glob("experiments/*.py")]
    for f in files:
        if f.is_file() and f.name != "poster.py":
            assert not re.search(r"(speed(?!up)\w*|max_vel|v_nominal)\s*[:=]\s*(float\s*=\s*)?[0-9]", f.read_text()), f


def test_the_log_as_a_spreadsheet(tmp_path):
    log = TripLog()
    log.wish(trip=1, day=739000, minute=675.5, metres_now=325.5, metres_wished=415.6, saves_s=31.2, x_y="1 2")
    log.add(trip=1, link=5, x1=0.0, y1=0.0, x2=1.0, y2=0.0, day=739000, minute=675.5, predicted_s=40.0, actual_s=61.24, people=3)
    log.write_csv(tmp_path / "t.csv")
    head, row = (r.split(",") for r in (tmp_path / "t.csv").read_text().splitlines())
    r = dict(zip(head, row))
    assert (r["entry_time"], r["exit_time"], r["time_bin"], r["actual_s"]) == ("11:15:30", "11:16:31", "45", "61.2")
    assert (tmp_path / "t_wishes.csv").read_text().splitlines()[1].endswith("11:15:30,326,416,31,1 2")


# --- people from SUMO or from a count -------------------------------------------------------------------------------
def test_people_file_becomes_seconds(tmp_path):
    (x1, y1), (x2, y2) = C.ends(SOUTH)
    f = tmp_path / "p.csv"
    f.write_text("# counted\nweekday,run,minute_from,minute_to,x1,y1,x2,y2,people,free_width_m\n"
                 f"1,1,645,650,{x1},{y1},{x2},{y2},100,2\n1,2,645,650,{x2},{y2},{x1},{y1},0,2\n")
    p = Counted(C, f, V)
    busy = p.extra(SOUTH, 1, 647)
    assert busy > 60 and p.extra(C.twin[SOUTH], 1, 647) == busy
    assert p.extra(SOUTH, 1, 651) == p.extra(SOUTH, 2, 647) == p.extra(MID, 1, 647) == 0
    assert p.extra(SOUTH, 8, 647) == 0 and p.extra(SOUTH, 15, 647) == busy         # weeks take the runs in turn


def test_two_walks_between_the_same_junctions_are_told_apart(tmp_path):
    pairs = {}
    for w in set(C.walk.values()):
        pairs.setdefault(frozenset(C.links[w][:2]), []).append(w)
    twins = [p for p in pairs.values() if len(p) > 1]
    assert twins
    for p in twins:
        for w in p:
            (x1, y1), (x2, y2) = C.ends(w)
            f = tmp_path / "p.csv"
            f.write_text("weekday,run,minute_from,minute_to,x1,y1,x2,y2,people,free_width_m,metres\n"
                         f"1,1,645,650,{x1},{y1},{x2},{y2},100,2,{C.metres(w):.1f}\n")
            assert Counted(C, f, V).extra(w, 1, 647) > 0


def test_people_file_without_a_column_says_so(tmp_path):
    (tmp_path / "p.csv").write_text("weekday,run,minute_from\n1,1,645\n")
    with pytest.raises(ValueError, match="minute_to"):
        Counted(C, tmp_path / "p.csv", V)


def test_sumo_output_is_counted_on_the_right_walk(tmp_path):
    pts = C.links[SOUTH][3]
    x, y = (pts[0][0] + pts[1][0]) / 2 + 100, (pts[0][1] + pts[1][1]) / 2
    steps = "".join(f'<timestep time="{t}.00">' + (f'<person id="a" x="{x}" y="{y}" speed="1.2"/>' if t < 150 else "")
                    + '<vehicle id="v" x="0" y="0"/></timestep>' for t in range(600))
    (tmp_path / "f.xml").write_text(f"<fcd-export>{steps}</fcd-export>")
    assert count(C, tmp_path / "f.xml", offset=(100, 0)) == {(C.walk[SOUTH], 0): 0.5}


def test_the_interval_is_right_for_few_seeds():
    from experiments.run import interval
    m, lo, hi = interval([1.0, 2.0, 3.0])
    assert m == 2 and hi - m == pytest.approx(4.30 / 3 ** 0.5)
