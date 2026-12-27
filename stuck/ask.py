"""Ask a small local model (llama.cpp's llama-server, no internet) what a stuck cart should do.

    llama-server -m Qwen3.5-2B-Q4_K_M.gguf --mmproj mmproj-F16.gguf -c 4096 --port 8091
Two ways to use the model: `ask` lets it decide, `look` lets it only say what it sees, and written rules decide."""
import base64
import json
import math
import time
import urllib.request
from collections import defaultdict

SYSTEM = """You help a small delivery cart on a university campus. The cart is 54 cm wide, slow, and has stopped because something is in its way. Someone from the team walks next to it. You pick what it does next.

wait: stand still. Right when what is in the way will soon move by itself: people walking through, a crowd between classes, a person who signals stop, a dog and its owner.
go_round: steer past it on the same path. Right only when it is a harmless thing or people who just stand there, and nothing says the area beyond is closed or dangerous.
other_way: turn and take another route. Right when the path is closed, blocked across its whole width, or being worked on.
call: ask the person next to the cart. Right when somebody may be hurt or needs help, when there is no safe way, or when you are not sure what you see.

Never go round tape, cones across the path, barriers, closed signs, wet or fresh ground, a leash, workers, or people who are helping somebody. If you do not understand the picture, call."""

SAYS = {"obstacle": "something is in the way", "walking-in": "someone is walking into its way", "too-close-to-turn": "it stands too close to something to turn"}


def describe(s):
    m = [f"The cart stands still for {s.stopped_s} s: {SAYS.get(s.stop, s.stop)}.",
         f"Laser scanner: the nearest thing is {s.ahead_m} m ahead, about {s.wide_m} m wide, and {'it moved' if s.moving else 'it did not move'} in the last 10 s.",
         f"Free paved width: {s.gap_left_m} m on the left of it, {s.gap_right_m} m on the right. The cart needs 0.95 m.",
         f"Camera detector: {', '.join(s.camera) if s.camera else 'nothing it knows'}. It has no words for cones, tape, signs, water, ice, boxes or branches.",
         "Another route: " + ("none." if s.other_way_s is None else f"yes, {s.other_way_s} s longer."), f"Light: {s.light}."]
    if s.minutes_to_class is not None:
        m.append(f"Classes start in {s.minutes_to_class} minutes.")
    return " ".join(m)


def ask(state, allowed, pictures=(), url="http://127.0.0.1:8091", timeout=120):
    """The model decides. It describes the pictures, gets the measurements and the rules above, and answers with one letter.
    -> dict(pick, chance of each choice, describe, seconds). pick is None when no usable answer comes in time."""
    a = _describe(pictures, url, timeout) if pictures else dict(text="", seconds=0.0)
    if a.get("error"):
        return dict(a, pick=None)
    letters = dict(zip("ABCD", allowed))
    told = f"The camera shows: {a['text']}\n" if pictures else ""
    text = told + describe(state) + "\nWhat should the cart do? Answer with one letter.\n" + "\n".join(f"{k}: {w}" for k, w in letters.items())
    b = _letter([{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}], letters, url, timeout)
    return dict(pick=b.pop("best"), **b, describe=a["text"]) | {"seconds": round(a["seconds"] + b["seconds"], 1)}


# --- the other way to use it: the model only says what it SEES, and written rules decide (rules.with_eyes) --------
LOOK_SYSTEM = """You are the eyes of a small delivery cart on a university campus. Its camera is only 45 cm above the ground, so people nearby show only their legs. The cart has stopped because something is in its way."""
DESCRIBE = """Picture 1 was taken a few seconds ago, 2.5 m further back. Picture 2 is now. Describe in one plain sentence what is in the way of the cart: name the things, say what people are doing, and read any sign."""
SEEN = {"person_down": "a person lies on the ground, or people kneel beside somebody",
        "closed_area": "tape, a striped barrier, a closed sign, or cones across the path",
        "bad_ground": "wet or fresh concrete, water, ice, snow, a hole, or a cable or hose on the ground",
        "worker": "a person in a safety vest or helmet",
        "animal": "a dog or another animal, with or without its owner",
        "vehicle": "a car, van, truck or machine",
        "object": "a box, bin, bicycle, scooter, bench, post, branch, or another thing",
        "people": "only people, on their feet or sitting, and nothing of the above",
        "unclear": "you cannot tell"}
LETTER = dict(zip("ABCDEFGHI", SEEN))
WHICH = "What fits best to what is in the way? Answer with one letter.\n" + "\n".join(f"{k}: {SEEN[w]}" for k, w in LETTER.items())


def look(pictures, url="http://127.0.0.1:8091", timeout=120):
    """The model only sees. -> dict(sees, chance of each word, describe, seconds)
    Letters, because with words a model that wants to say "box" is pushed to the first allowed word that starts like it."""
    a = _describe(pictures, url, timeout)
    if a.get("error"):
        return dict(a, sees=None)
    msgs = _first(pictures) + [{"role": "assistant", "content": a["text"]}, {"role": "user", "content": WHICH}]
    b = _letter(msgs, LETTER, url, timeout)
    return dict(sees=b.pop("best"), **b, describe=a["text"]) | {"seconds": round(a["seconds"] + b["seconds"], 1)}


def _first(pictures):
    return [{"role": "system", "content": LOOK_SYSTEM}, {"role": "user", "content": [*map(_picture, pictures), {"type": "text", "text": DESCRIBE}]}]


def _describe(pictures, url, timeout):
    return _send(_first(pictures), 60, url, timeout)


def _letter(messages, letters, url, timeout):
    """One token, and how likely each letter was."""
    b = _send(messages, 1, url, timeout)
    p = defaultdict(float)
    for t in b.get("top", ()):
        if t["token"].strip() in letters:
            p[letters[t["token"].strip()]] += math.exp(t["logprob"])
    out = dict(best=max(p, key=p.get) if p else None, chance={w: round(x / sum(p.values()), 3) for w, x in p.items()}, seconds=b["seconds"])
    return out | ({"error": b["error"]} if "error" in b else {})


def _picture(p):
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode()}}


def _send(messages, tokens, url, timeout):
    body = {"messages": messages, "temperature": 0, "seed": 1, "max_tokens": tokens, "logprobs": True, "top_logprobs": 20,
            "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": False}}
    t = time.time()
    try:
        r = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        c = json.load(urllib.request.urlopen(r, timeout=timeout))["choices"][0]
        return dict(text=c["message"]["content"].strip(), top=c["logprobs"]["content"][0]["top_logprobs"], seconds=round(time.time() - t, 1))
    except (OSError, ValueError, KeyError, IndexError) as e:
        return dict(error=str(e)[:200], seconds=round(time.time() - t, 1))
