"""Settings: one small object, filled from config/. The cart's speed is not in there: it comes from the robot."""
from dataclasses import dataclass, field
from pathlib import Path

from rerouting import robot

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Settings:
    speed_mps: float                                # the robot's drivetrain.service_speed. No default, on purpose
    slot_minutes: int
    k: float
    half_life_days: float
    obs_cap_s: float
    switch_s: float
    uturn_s: float
    backtrack_s: float
    max_switches: int
    max_wait_s: float
    closed_minutes: float
    timezone: str = "America/Chicago"
    use_history: bool = True
    groups: dict = field(default_factory=dict)      # name -> weekdays that behave alike (0 = Monday)

    def __post_init__(self):
        self.group_of = {d: g for g, ds in self.groups.items() for d in ds}


def load(path=ROOT / "config/reroute.yaml", **over) -> Settings:
    import yaml
    s = yaml.safe_load(Path(path).read_text())
    s.update(over)
    if "speed_mps" not in s:
        s["speed_mps"] = robot.service_speed()
    return Settings(**s)
