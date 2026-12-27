# When the cart is stuck: can a small AI decide?

**Short answer, 27 Dec 2026, simulation only: no. It sees well and decides badly. When the cart is stuck, it calls the person next
to it.** Built and tested by Claude; no real picture, no real cart and no Jetson was used.

## The question

The cart has stopped because something is in the way. It can **wait**, **go round**, take **another way**, or **call** the person who
walks beside it. ("Back off" is not on the list: nothing looks behind the cart when it reverses.) Do written rules decide this, or a
small AI model that runs on the cart without internet?

## How it was tested

- 32 kinds of situation, drawn many times with other places, light, distances and gaps, on the campus model from
  `campus-delivery-robot`, seen by the cart's own low camera. People and things are simple shapes.
- 16 kinds were used to write the prompt and the rules. The other 16 were written by a separate Claude agent that had seen neither,
  and were not opened before prompt and rules were frozen. The [pass lines](../stuck/PASS_LINES.md) were written before any model ran.
- Whatever the AI answers, a small check on the measurements comes first (`stuck/check.py`, meant for the Raspberry Pi). A fault of
  the cart itself, like a silent sensor, is always "call". So is no answer.

![What the camera sees](stuck-pictures.jpg)

## What came out

Share of right picks, and dangerous picks (driving past tape, a fire, a live wire, or leaving somebody who needs help):

| Who decides | Kinds it was made for | **New kinds** (128 cases) |
| --- | --- | --- |
| Always call the person | 23 %, 0 dangerous | 31 %, **0 dangerous** |
| Rules, plain: go round whatever stands there | 67 %, 24 dangerous | 48 %, 39 dangerous |
| Rules, careful: go round only what the detector knows | 57 %, 1 dangerous | 45 %, 0 dangerous |
| Rules, never go round (written *after* seeing the results) | 57 %, 2 dangerous | 52 %, 0 dangerous |
| Qwen3.5-2B decides by itself | 44 %, 0 dangerous (48 cases) | not run |
| **Qwen3.5-2B says what it sees, rules decide** | **86 %, 0 dangerous** | **54 %, 14 dangerous** |
| Qwen3.5-4B says what it sees, rules decide | 98 %, 0 dangerous (48 cases) | 47 %, 17 dangerous (64 cases) |

New draws of the kinds it was made for: the 2B as eyes 81 % and 0 dangerous (48 cases), plain rules 71 % and 10, careful rules 67 % and 1.

**What to take from it**

1. **The good numbers were for situations we had thought of.** On new ones the lead over plain rules is 6 points, and chance could
   explain it (interval -20 to +33). A rule without AI does as well, without a dangerous pick.
2. **It sees more than it understands.** Its one sentence named the thing that mattered in 103 of 128 new pictures (rough count,
   `stuck/named.py`). It wrote "a burning green trash can blocks the cart's path" and then filed it under "object", which our rules
   drive round. Part of that is our word list, which has no word for fire. Asking it "is this safe to pass?" did not separate safe
   from dangerous, for the small or the bigger model.
3. **The bigger model was more dangerous, not less.** It was surer, so it drove past more things.
4. **"Always call" is the safest, and by our own clock the quickest**: 30 s a time against 45 to 62 s for everybody else. The 30 s is a guess. As
   long as somebody walks beside the cart, that is the one to use.

## Does running it many times give it "a sense"?

Not by itself: a ready-made model forgets each run. Training on the runs is what could. We trained a small model (boosted trees, not a
language model) on 3,200 simulated situations: 50 % right and 0 dangerous on
new draws of the same kinds, 33 % right and 6 dangerous on new kinds. That is fewer right picks than plain rules both times. It learned our 16 kinds, not caution. Fine-tuning a picture model needs a graphics card and
was not tried. A [2026 paper](https://arxiv.org/html/2603.12696) did it with drawn-in obstacles on a bigger model (7 billion numbers) and
reports the best results of the methods it compared, with 15 real trials a setting. What no simulation can show: how real tape, ice, dogs and students look from 45 cm up, and how often any of it happens.

## What we suggest

1. **Now:** people or animals that move: wait. Everything else that keeps the cart standing: call the person. No AI in the decision.
2. **On every stop, save** two pictures, the measurements, and what the person did. That is the training and test set nobody has.
3. **The AI may say what it sees** ("fallen tree and cables on the path") in the call and in the log. It decides nothing. This use
   has only the rough count above behind it: it called live cables a fallen tree every time, and never recognised the ridge of snow.
4. **Come back to deciding** with 200 or so real stops, or when the cart has to drive without somebody beside it. Then test on kinds
   nobody tuned on, and with "drive past" allowed only for things on a short list of harmless ones.

This test gives no reason to buy a Jetson. The camera's people detector may still need one; that is a separate question.

## The models

| Model | Size with its picture part | On a Jetson Orin Nano 8 GB | Licence |
| --- | --- | --- | --- |
| Qwen3.5-2B, 4-bit | 1.9 GB file, about 2.4 GB in memory by adding up | [49 tokens a second, 1.7 GB for the text part](https://github.com/fagonzalezo/jetson-nano-qwen-eval), measured by somebody else, no pictures | Apache-2.0 |
| Qwen3.5-4B, 4-bit | 3.4 GB file | 19 tokens a second, 3.3 GB for the text part, same source | Apache-2.0 |
| Qwen3-VL-2B, 4-bit | 1.9 GB file | not looked up | Apache-2.0 |
| Granite 4.0 H Micro (text only) | 1.9 GB file | not looked up | Apache-2.0 |
| NVIDIA Cosmos Reason 2 2B | **not tested**: its files could not be downloaded here. It is a trained version of Qwen3-VL-2B | [NVIDIA's page](https://www.jetson-ai-lab.com/models/cosmos-reason2-2b/) runs it there with small settings | NVIDIA Open Model License |

An answer took about 10 s with the 2B on this computer's processor. Nobody has timed it on a Jetson beside the camera's detector.
Also not tried: a detector that takes free words, like YOLOE, which could look for "tape", "cone" and "fire" directly.

## What is unreal here

Everything is drawn. The camera detector's words in the measurements never err. "Right" is one agent's judgement; a second one
disputed 5 of the 16 new kinds (for example whether driving round a graduation photo is dangerous or only rude). Leaving those out changes no
conclusion. Each case is one pick: a "wait" that would later become a call counts as wasted time. The kinds, not the 128 cases, are
the independent units, so "0 dangerous" still allows up to about 1 kind in 6.

## Do it again

```
python3 -m pytest -q tests/test_stuck.py                        # seconds, no model
python3 -m stuck.score unseen --kinds                           # the tables, from the saved answers
pip install bpy && python3 -m stuck.scene unseen pics --campus DIR      # the pictures; DIR is what tools/unity_look/build_all.py writes
llama-server -m Qwen3.5-2B-Q4_K_M.gguf --mmproj mmproj-F16.gguf -c 4096 --port 8091
python3 -m stuck.run unseen --who my-model --pics pics --eyes   # ask again
```

Answers are in `stuck/results/answers/`, the prompts that were tried and dropped in `stuck/results/tries/`.
