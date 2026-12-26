"""Settings: one small object, filled from the two YAML files. The speed comes from the robot when it is there."""
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Settings:
    speed_mps: float = 0.80
    slot_minutes: int = 15
    k: float = 5
    half_life_days: float = 28
    obs_cap_s: float = 240
    switch_s: float = 10
    uturn_s: float = 10
    backtrack_s: float = 120
    max_switches: int = 3
    max_wait_s: float = 60
    class_change_before_min: float = 15
    class_change_after_min: float = 0
    closed_minutes: float = 20
    near_min: float = 20
    phase_minutes: float = 5
    use_history: bool = True
    groups: dict = field(default_factory=lambda: {"MW": [0, 2], "TR": [1, 3], "F": [4], "WE": [5, 6]})
    starts: dict = field(default_factory=dict)      # group -> class start times, minutes after midnight

    def __post_init__(self):
        self.group_of = {d: g for g, ds in self.groups.items() for d in ds}

    def class_change(self, weekday: int, minute: float) -> bool:
        """The hand-written rule's window. The learner does not use it."""
        return any(s - self.class_change_before_min <= minute < s + self.class_change_after_min
                   for s in self.starts.get(self.group_of[weekday], ()))

    @property
    def phases(self):
        n = int(-(-self.near_min // self.phase_minutes))
        return range(-n, n)

    def class_start(self, weekday: int, minute: float):
        return min(self.starts[self.group_of[weekday]], key=lambda s: abs(minute - s))

    def phase(self, weekday: int, minute: float):
        """Which five minutes before or after the nearest class start, or None when it is more than 20 minutes away."""
        off = min((minute - s for s in self.starts.get(self.group_of[weekday], ())), key=abs, default=99)
        return int(off // self.phase_minutes) if abs(off) < self.near_min else None


def load(reroute_yaml=ROOT / "config/reroute.yaml", class_yaml=ROOT / "config/class_times.yaml", **over) -> Settings:
    import yaml
    s = yaml.safe_load(Path(reroute_yaml).read_text())
    b = yaml.safe_load(Path(class_yaml).read_text())
    s["groups"] = b["groups"]
    s["starts"] = {g: [int(t[:2]) * 60 + int(t[3:]) for t in ts] for g, ts in b["starts"].items()}
    if os.environ.get("CART_YAML"):                 # the robot repo's params/cart.yaml is the one source of truth
        s["speed_mps"] = yaml.safe_load(Path(os.environ["CART_YAML"]).read_text())["drivetrain"]["service_speed"]
    s.update(over)
    return Settings(**s)
