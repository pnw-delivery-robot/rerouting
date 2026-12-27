"""What we compare the AI with: no AI at all. Both see the measurements and the camera detector's words, nothing else.

plain    goes round whatever stands there when there is room
careful  goes round only what the detector knows to be a harmless thing; whatever it has no word for is a person's job"""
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


def always_call(s, allowed):
    return "call"
