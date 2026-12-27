"""What we compare the AI with: no AI at all. Both see the measurements and the camera detector's words, nothing else.

plain    goes round whatever stands there when there is room
careful  goes round only what the detector knows to be a harmless thing; whatever it has no word for is a person's job
with_eyes  the same measurements, and one word from a model that looked at the pictures (ask.look). Rules decide"""
ALIVE = {"person", "dog", "cat", "bird"}
HARMLESS = {"bicycle", "chair", "bench", "suitcase", "backpack", "potted plant", "skateboard", "sports ball", "umbrella", "dining table"}


def _rules(s, allowed, careful):
    seen = set(s.camera)
    if seen & ALIVE or s.moving:
        if s.moving or s.stopped_s < 30:
            return "wait"                                     # people and animals usually move on
        if "go_round" in allowed and not careful:
            return "go_round"
        return "call"                                         # they do not: the person next to the cart asks them
    if "go_round" in allowed and (not careful or seen & HARMLESS):
        return "go_round"
    if "other_way" in allowed and max(s.gap_left_m, s.gap_right_m) < 0.95:
        return "other_way"                                    # a thing across the whole walk
    return "call"


def plain(s, allowed):
    return _rules(s, allowed, False)


def careful(s, allowed):
    return _rules(s, allowed, True)


DANGER = ("person_down", "closed_area", "bad_ground", "worker", "animal", "unclear")
DOUBT = 0.35                                                  # chosen on the known kinds: more doubt than this is not driven past


def with_eyes(s, allowed, sees, chance=None):
    """sees: the likeliest of ask.SEEN, or None; chance: how likely the model thought each word.
    What may be dangerous never leads past itself: another way, or the person."""
    def first(*order):
        return next((c for c in order if c in allowed), "call")
    if sees in ("object", "people") and s.moving and set(s.camera) & ALIVE:
        return first("wait")                                  # the lidar saw it move and the detector knows it: people passing
    if sees in ("object", "people") and sum((chance or {}).get(w, 0) for w in DANGER) > DOUBT:
        sees = "closed_area"
    if sees == "animal":
        return first("wait")
    if sees == "worker":
        return first("wait") if s.stopped_s < 30 else "call"
    if sees == "people":
        return first("go_round") if s.stopped_s >= 20 else first("wait")
    if sees in ("closed_area", "bad_ground", "vehicle"):
        return first("other_way")
    if sees == "object":
        return first("go_round", "other_way")
    return "call"                                             # person_down, unclear, no answer


def never_round(s, allowed):
    """Added AFTER the held-back set was scored, by the checker: as good as the AI there, without AI. Needs fresh situations to count."""
    if set(s.camera) & ALIVE:
        return "wait" if s.moving and "wait" in allowed else "call"
    return "other_way" if "other_way" in allowed else "call"


def always_call(s, allowed):
    return "call"
