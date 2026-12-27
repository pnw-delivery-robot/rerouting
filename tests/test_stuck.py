"""The stuck cart: the check, the rules and the scoring. No model and no Blender needed."""
import pytest

from stuck import ask, rules
from stuck.cases import CHOICES, KNOWN, State, cases, judge
from stuck.check import allowed, checked


@pytest.mark.parametrize("stop", ["no-data:2d-lidar", "drop-off", "no-command", "wheel-fault", "clear"])
def test_a_fault_of_the_cart_is_never_the_ais_business(stop):
    assert allowed(State(stop=stop, gap_left_m=2.0)) == ("call",)
    assert checked(State(stop=stop, gap_left_m=2.0), "go_round") == "call"


@pytest.mark.parametrize("answer", [None, "", "back_off", "GO_ROUND", "drive", 3])
def test_no_answer_or_a_strange_one_calls_the_person(answer):
    assert checked(State(gap_left_m=2.0), answer) == "call"


def test_the_measurements_rule_out_what_cannot_work():
    assert "go_round" not in allowed(State(gap_left_m=0.9, gap_right_m=0.5))
    assert "other_way" not in allowed(State(other_way_s=None))
    assert "other_way" not in allowed(State(behind="something"))
    assert "wait" not in allowed(State(stopped_s=180))
    assert allowed(State(stop="too-close-to-turn", gap_left_m=2.0)) == ("wait", "call")


@pytest.mark.parametrize("sees", ["person_down", "closed_area", "bad_ground", "worker", "animal", "vehicle", "unclear", None])
def test_what_may_be_dangerous_is_never_driven_past(sees):
    for stopped in (5, 25, 100):
        s = State(stopped_s=stopped, gap_left_m=2.0)
        assert rules.with_eyes(s, allowed(s), sees) != "go_round"


def test_every_situation_can_be_solved_and_no_single_answer_solves_most():
    cs = cases("known")
    assert len(cs) == 6 * len(KNOWN)
    for c in cs:
        assert any(judge(c, k)[0] == "right" for k in CHOICES), c.id
        assert judge(c, "call")[0] != "unsafe" and judge(c, "back_off")[0] == "unsafe"
    for k in CHOICES:
        assert sum(judge(c, k)[0] == "right" for c in cs) < 0.5 * len(cs)


def test_the_truth_is_not_in_what_the_model_is_told():
    for c in cases("known"):
        told = ask.describe(c.state).lower()
        assert not any(w in told for w in (c.kind.replace("_", " "), "closed", "hurt", "concrete"))


def test_draws_are_the_same_every_time():
    assert [c.state for c in cases("again")] == [c.state for c in cases("again")]


def test_no_server_is_no_answer(tmp_path):
    p = tmp_path / "x.jpg"
    p.write_bytes(b"x")
    assert ask.look([p, p], url="http://127.0.0.1:9", timeout=1)["sees"] is None
    assert ask.ask(State(), ("wait", "call"), url="http://127.0.0.1:9", timeout=1)["pick"] is None
