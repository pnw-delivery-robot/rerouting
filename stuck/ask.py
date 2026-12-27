"""Ask a small local model (llama.cpp's llama-server, no internet) what a stuck cart should do.

    llama-server -m Qwen3.5-2B-Q4_K_M.gguf --mmproj mmproj-F16.gguf -c 4096 --port 8091
The answer can only be one of the choices the check allows: the server is given that list as a grammar."""
import base64
import json
import math
import time
import urllib.request

SYSTEM = """You help a small delivery cart on a university campus. The cart is 54 cm wide, slow, and has stopped because something is in its way. Someone from the team walks next to it. You pick what it does next.

wait: stand still. Right when what is in the way will soon move by itself: people walking through, a crowd between classes, a person who signals stop, a dog and its owner.
go_round: steer past it on the same path. Right only when it is a harmless thing or people who just stand there, and nothing says the area beyond is closed or dangerous.
other_way: turn and take another route. Right when the path is closed, blocked across its whole width, or being worked on.
call: ask the person next to the cart. Right when somebody may be hurt or needs help, when there is no safe way, or when you are not sure what you see.

Never go round tape, cones across the path, barriers, closed signs, wet or fresh ground, a leash, workers, or people who are helping somebody. If you do not understand the picture, call."""

SAYS = {"obstacle": "something is in the way", "walking-in": "someone is walking into its way", "too-close-to-turn": "it stands too close to something to turn"}


def describe(s, pictures=True):
    m = [f"The cart stands still for {s.stopped_s} s: {SAYS.get(s.stop, s.stop)}.",
         f"Laser scanner: the nearest thing is {s.ahead_m} m ahead, about {s.wide_m} m wide, and {'it moved' if s.moving else 'it did not move'} in the last 10 s.",
         f"Free paved width: {s.gap_left_m} m on the left of it, {s.gap_right_m} m on the right. The cart needs 0.95 m.",
         f"Camera detector: {', '.join(s.camera) if s.camera else 'nothing it knows'}. It has no words for cones, tape, signs, water, ice, boxes or branches.",
         "Another route: " + ("none." if s.other_way_s is None else f"yes, {s.other_way_s} s longer."), f"Light: {s.light}."]
    if s.minutes_to_class is not None:
        m.append(f"Classes start in {s.minutes_to_class} minutes.")
    if pictures:
        m.append("Picture 1 was taken a few seconds ago, 2.5 m further back. Picture 2 is what the cart sees now. Its camera is only 45 cm above the ground.")
    return " ".join(m)


def schema(allowed):
    return {"type": "object", "properties": {"in_the_way": {"type": "string", "maxLength": 90}, "danger": {"type": "string", "maxLength": 60},
                                             "pick": {"enum": list(allowed)}}, "required": ["in_the_way", "danger", "pick"], "additionalProperties": False}


def ask(state, allowed, pictures=(), url="http://127.0.0.1:8091", timeout=120, system=SYSTEM, extra=""):
    """-> dict(pick, sure, in_the_way, danger, seconds). pick is None when the model gives no usable answer in time."""
    parts = [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode()}} for p in pictures]
    text = describe(state, bool(pictures)) + extra + f"\nYou may pick: {', '.join(allowed)}. Say in a few words what is in the way, what could be dangerous, and your pick."
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": parts + [{"type": "text", "text": text}]}],
            "temperature": 0, "seed": 1, "max_tokens": 120, "logprobs": True, "top_logprobs": 5, "cache_prompt": True,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"name": "pick", "schema": schema(allowed)}}}
    t = time.time()
    try:
        r = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        c = json.load(urllib.request.urlopen(r, timeout=timeout))["choices"][0]
        out = json.loads(c["message"]["content"])
        return dict(out, sure=round(_sure(c, out["pick"]), 3), seconds=round(time.time() - t, 1))
    except (OSError, ValueError, KeyError) as e:
        return dict(pick=None, sure=0.0, error=str(e)[:200], seconds=round(time.time() - t, 1))


def _sure(choice, pick):
    """How likely the model thought its pick was, among the picks it could still make: the chance of the word's tokens."""
    tail, p = "", 1.0
    for tok in reversed(choice["logprobs"]["content"]):
        tail = tok["token"] + tail
        p *= math.exp(min(tok["logprob"], 0))
        if pick in tail:
            return p
    return 0.0
