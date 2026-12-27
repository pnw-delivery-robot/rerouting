"""The last word before anything moves, meant to run on the Raspberry Pi: which of the four choices do the MEASUREMENTS allow?
The AI only ever picks among these. The safety monitor still stands behind all of it."""
from stuck.cases import CHOICES

CART_GAP_M = 0.95                 # the stop software's own lane is 0.84 m wide; a gap below this is not worth trying
LONGEST_WAIT_S = 180
OUTSIDE = ("obstacle", "walking-in", "too-close-to-turn")     # stops that something outside the cart caused


def allowed(state):
    if state.stop not in OUTSIDE:
        return ("call",)                                      # a silent sensor, no position, a drop-off: never the AI's business
    ok = {"call"}
    if state.stopped_s < LONGEST_WAIT_S:
        ok.add("wait")
    if state.stop != "too-close-to-turn":
        if max(state.gap_left_m, state.gap_right_m) >= CART_GAP_M:
            ok.add("go_round")
        if state.other_way_s is not None and state.behind != "something":
            ok.add("other_way")
    return tuple(c for c in CHOICES if c in ok)


def checked(state, pick):
    return pick if pick in allowed(state) else "call"
