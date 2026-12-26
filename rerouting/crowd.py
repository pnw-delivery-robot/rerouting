"""People ahead -> extra seconds. The poster needs this number and never says where it comes from.
Curve: simulated robot in a 5 m corridor (Transportation Research Record 2025, doi 10.1177/03611981251332248), as a
share of its free speed. NOT measured on our cart: replace the table after the first drives."""
CURVE = [(0.0, 1.0), (0.10, 0.95), (0.40, 0.76), (0.70, 0.46), (1.2, 0.20)]     # people per m2, share of speed


def share_of_speed(people_per_m2):
    for (d0, s0), (d1, s1) in zip(CURVE, CURVE[1:]):
        if people_per_m2 <= d1:
            return s0 + (s1 - s0) * (people_per_m2 - d0) / (d1 - d0)
    return CURVE[-1][1]


def extra_seconds(people, metres_seen, free_width_m, metres_left, speed_mps):
    """People counted in the stretch the cart can see, taken as true for the rest of the walk."""
    area = max(metres_seen * free_width_m, 1.0)
    return metres_left / speed_mps * (1 / share_of_speed(people / area) - 1)
