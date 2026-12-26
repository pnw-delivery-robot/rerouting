"""The robot's own numbers. One source: the robot repo, `campus-delivery-robot`. Nothing here is a copy or a default.

It is looked for in $ROBOT_REPO, else beside this repo. Clone it with:
    git clone --depth 1 https://github.com/pnw-delivery-robot/campus-delivery-robot ../campus-delivery-robot
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def repo():
    return Path(os.environ.get("ROBOT_REPO") or ROOT.parent / "campus-delivery-robot")


def _file(name, env):
    p = Path(os.environ.get(env) or repo() / name)
    if not p.is_file():
        raise SystemExit(f"I need the robot's {name} and it is not at {p}.\n"
                         f"Clone campus-delivery-robot beside this repo, or set ROBOT_REPO to where it is.")
    return p


def graph():
    """The campus map: junctions and walks."""
    return _file("cart_navigation/graphs/pnw_hammond.geojson", "CAMPUS_GRAPH")


def service_speed():
    """Metres per second the cart is meant to drive: drivetrain.service_speed in params/cart.yaml."""
    import yaml
    p = _file("params/cart.yaml", "CART_YAML")
    try:
        return float(yaml.safe_load(p.read_text())["drivetrain"]["service_speed"])
    except (KeyError, TypeError, ValueError):
        raise SystemExit(f"{p} has no number at drivetrain.service_speed") from None
