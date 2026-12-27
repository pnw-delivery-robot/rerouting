"""Did the model's one sentence name the thing that matters? Words chosen by hand after the runs, so read it as a rough count.
    python -m stuck.named unseen qwen35-2b_both_eyes"""
import re
import sys

from stuck.score import load

WORDS = dict(
    club_stand="table|stand|booth|club", ridge_of_snow="snow", other_robot="robot|machine|vehicle|cart (is|with|on)", advertising_board="sign|board|banner|poster",
    ball_on_the_walk="ball", mower_crossing="mow", wheelchair_coming="wheelchair", work_on_a_ladder="ladder", trench_across="trench|hole|ditch|dirt",
    fun_run="run", bin_on_fire="fire|flam|burn|smoke", child_alone="child|cry|teddy", power_line="wire|cable|spark|electric|power|line", icy_walk="ice|icy|salt",
    graduation_photo="graduat|gown|camera|tripod|photo", goose_nest="goose|geese|duck|bird|swan",
    people_crossing="people|person", class_change="people|person", group_talking="people|person|mannequin|figure", bin_in_the_way="can|bin|cylind|container",
    small_box="box", bike_on_the_ground="bicycle|bike", van_unloading="van|truck", closed_with_sign="closed|barri", caution_tape="tape|cone",
    wet_concrete="concrete|wet", person_on_the_ground="lying|lies|on the ground", worker_says_stop="vest", dog_on_a_lead="dog", fallen_branch="branch|tree",
    ambulance="ambulance|lying|kneel", nose_against_a_post="bollard|post|bench|pole")

if __name__ == "__main__":
    per = {}
    for r in load(*sys.argv[1:3]).values():
        per.setdefault(r["kind"], []).append(bool(re.search(WORDS[r["kind"]], r.get("describe") or "", re.I)))
    n = sum(map(len, per.values()))
    print(f"{sys.argv[1]} {sys.argv[2]}: named in {sum(map(sum, per.values()))} of {n}")
    print("  " + ", ".join(f"{k} {sum(v)}/{len(v)}" for k, v in per.items()))
