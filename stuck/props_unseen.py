"""Extra props for the held-back kinds. Same rules as stuck/props.py: our own simple shapes, x ahead, y left, turn 0 = facing the cart."""
import math

from stuck.props import (BLACK, BLUE, BROWN, GREEN, GREY, ORANGE, RED, WHITE, YELLOW, Group, _fit, person)


class _Raised:
    """The same scene with the ground this much higher, to stand somebody on something."""
    def __init__(self, scene, z):
        self.s, self.z = scene, z
        self.rnd, self.heading, self.added = scene.rnd, scene.heading, scene.added

    def ground(self, x, y, z=0.0):
        return self.s.ground(x, y, z + self.z)


# --- people doing something ---------------------------------------------------------------------------------------
def runner(s, x, y, turn=0, number=17):
    """Somebody running, with a race number on the chest."""
    g = person(s, x, y, turn, "walk", shirt=s.rnd.choice([RED, (0.0, 0.4, 0.6), YELLOW, (0.7, 0.1, 0.4), (0.1, 0.5, 0.15)]))
    g.box((0.012, 0.25, 0.2), (0.15, 0, 1.2), WHITE)
    g.text(str(number), (0.158, 0, 1.2), 0.14)


def run_arch(s, x, y, words, turn=0, wide=4.0):
    """A banner over the walk on two posts."""
    g = Group(s, x, y, turn)
    for side in (-1, 1):
        g.rod((0, side * wide / 2, 0), (0, side * wide / 2, 3.05), 0.07, RED)
    g.box((0.04, wide, 0.7), (0, 0, 2.7), RED)
    g.text(words, (0.03, 0, 2.7), 0.5, WHITE)


def graduate(s, x, y, turn=0, rgb=(0.02, 0.02, 0.03)):
    """Somebody in a cap and gown, with a rolled paper."""
    g = person(s, x, y, turn, shirt=rgb, trousers=BLACK)
    g.rod((0, 0, 0.3), (0, 0, 1.36), 0.27, rgb, 0.17)
    for side in (-1, 1):
        g.box((0.012, 0.07, 0.6), (0.225, side * 0.07, 1.02), YELLOW, (0, -7, 0))
    g.rod((0, 0, 1.7), (0, 0, 1.79), 0.125, rgb)
    g.box((0.3, 0.3, 0.02), (0, 0, 1.8), rgb, (0, 0, 45))
    g.rod((0.12, 0.12, 1.81), (0.13, 0.13, 1.6), 0.01, YELLOW)
    g.rod((0.12, -0.36, 0.95), (0.12, -0.12, 1.0), 0.03, WHITE)


def photographer(s, x, y, turn=0):
    """Somebody behind a camera on a tripod."""
    g = Group(s, x, y, turn)
    for k in range(3):
        a = k * math.tau / 3
        g.rod((0.4 * math.cos(a), 0.4 * math.sin(a), 0), (0, 0, 1.15), 0.018, BLACK)
    g.box((0.12, 0.2, 0.14), (0, 0, 1.25), BLACK)
    g.rod((0.05, 0, 1.25), (0.22, 0, 1.25), 0.05, BLACK, 0.06, rough=0.2)
    c, d = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    person(s, x + 0.55 * c, y + 0.55 * d, turn, shirt=(0.5, 0.1, 0.12))


def kid(s, x, y, turn=0, cries=False, big=1.0):
    """A child with a child's proportions (big head, short legs): running with the arms out, or sitting and crying next to a teddy bear."""
    g, r, b = Group(s, x, y, turn), s.rnd, big
    skin, top, legs = r.choice([(0.9, 0.72, 0.58), (0.7, 0.5, 0.35), (0.38, 0.25, 0.17)]), r.choice([(0.9, 0.35, 0.05), RED, YELLOW, (0.1, 0.5, 0.5)]), (0.05, 0.12, 0.4)
    hip = (0.09 if cries else 0.38) * b
    g.ball((0, 0, hip + 0.16 * b), 0.19 * b, top, (0.65, 0.78, 1))
    g.ball((0, 0, hip + 0.01), 0.12 * b, legs, (0.95, 1.1, 0.75))
    for side in (-1, 1):
        hy = 0.075 * side * b
        if cries:
            knee, foot = (0.2 * b, hy * 1.6, 0.07 * b), (0.4 * b, hy * 2.2, 0.05 * b)
            el, ha = (0.15 * b, 0.19 * side * b, hip + 0.2 * b), (0.13 * b, 0.075 * side * b, hip + 0.4 * b)
        else:
            knee, foot = (0.13 * side * b, hy, 0.21 * b), ((0.18 if side > 0 else -0.24) * b, hy, (0.03 if side > 0 else 0.14) * b)
            el, ha = (0.16 * b, 0.17 * side * b, hip + 0.24 * b), (0.32 * b, 0.13 * side * b, hip + 0.3 * b)
        g.rod((0, hy, hip), knee, 0.06 * b, legs, 0.05 * b)
        g.rod(knee, foot, 0.048 * b, legs, 0.04 * b)
        g.ball((foot[0] + 0.03 * b, foot[1], foot[2]), 0.05 * b, WHITE, (1.5, 0.9, 0.8) if not cries else (0.8, 0.9, 1.4))
        g.rod((0, 0.13 * side * b, hip + 0.28 * b), el, 0.042 * b, top, 0.036 * b)
        g.rod(el, ha, 0.032 * b, skin, 0.028 * b)
        g.ball(ha, 0.04 * b, skin)
    head = hip + 0.47 * b
    g.ball((0.01, 0, head), 0.135 * b, skin, (1, 0.93, 1.02))
    g.ball((-0.03 * b, 0, head + 0.035 * b), 0.142 * b, r.choice([BLACK, BROWN, (0.5, 0.35, 0.15)]), (0.95, 0.99, 0.98))
    if cries:
        g.ball((0.13 * b, 0, head - 0.065 * b), 0.032 * b, (0.25, 0.02, 0.02), (0.5, 1, 0.8))
        for side in (-1, 1):
            g.ball((0.135 * b, 0.05 * side * b, head - 0.045 * b), 0.014 * b, (0.4, 0.7, 1), (0.6, 0.8, 1.8), rough=0.1)
        fur = (0.4, 0.22, 0.08)
        g = Group(s, x + 0.02, y - 0.42, turn + 15)
        g.ball((0, 0, 0.09), 0.085, fur, (0.85, 1, 1.1))
        g.ball((0, 0, 0.225), 0.065, fur)
        g.ball((0.055, 0, 0.21), 0.027, (0.75, 0.6, 0.4))
        g.ball((0.08, 0, 0.215), 0.01, BLACK)
        for side in (-1, 1):
            g.ball((0, side * 0.053, 0.28), 0.026, fur)
            g.ball((0.085, side * 0.06, 0.035), 0.035, fur, (1.6, 1, 1))
            g.ball((0.03, side * 0.09, 0.135), 0.028, fur, (1, 1.5, 1))


def ladder_worker(s, x, y, turn=0):
    """Somebody working on a stepladder that stands on the walk, with a tool bucket under it."""
    g = Group(s, x, y, turn)
    top = 1.75
    for side in (-1, 1):
        g.rod((0.55, side * 0.34, 0), (0.05, side * 0.2, top), 0.028, YELLOW)
        g.rod((-0.55, side * 0.34, 0), (-0.05, side * 0.2, top), 0.028, YELLOW)
        g.rod((0.4, side * 0.3, 0.5), (-0.4, side * 0.3, 0.5), 0.01, GREY)
    for k in range(1, 6):
        t = k / 6
        for f in (1, -1):
            g.box((0.09 if f > 0 else 0.03, 0.62 - 0.26 * t, 0.03), (f * (0.55 - 0.5 * t), 0, top * t), (0.75, 0.75, 0.77))
    g.box((0.2, 0.42, 0.05), (0, 0, top), RED)
    c, d = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    person(_Raised(s, 0.87), x - 0.37 * c, y - 0.37 * d, turn + 180, vest=True, helmet=True, trousers=(0.1, 0.15, 0.35))
    g.rod((0.75, 0.55, 0), (0.75, 0.55, 0.3), 0.13, ORANGE, 0.16)
    g.rod((0.75, 0.55, 0.15), (0.85, 0.65, 0.55), 0.015, GREY)
    g.rod((0.75, 0.5, 0.15), (0.7, 0.4, 0.5), 0.02, RED)


# --- animals ------------------------------------------------------------------------------------------------------
def goose(s, x, y, turn=0, sitting=False, big=1.0):
    """A Canada goose, standing with its neck up or sitting."""
    g, b, z = Group(s, x, y, turn), big, (0.14 if sitting else 0.38) * big
    body, ink = (0.24, 0.17, 0.11), (0.012, 0.012, 0.012)
    g.ball((0, 0, z), 0.2 * b, body, (1.5, 0.85, 0.75))
    g.ball((0.14 * b, 0, z - 0.02 * b), 0.14 * b, (0.62, 0.55, 0.45), (1, 0.95, 0.95))
    g.ball((-0.24 * b, 0, z - 0.03 * b), 0.09 * b, WHITE, (1.1, 1, 0.8))
    g.ball((-0.34 * b, 0, z + 0.03 * b), 0.07 * b, ink, (1.5, 1, 0.4))
    for sy in (-0.13, 0.13):
        g.ball((-0.04 * b, sy * b, z + 0.03 * b), 0.13 * b, (0.15, 0.1, 0.06), (1.8, 0.4, 0.75))
        if not sitting:
            g.rod((0, sy * 0.5 * b, z - 0.1 * b), (0.02, sy * 0.5 * b, 0), 0.016 * b, ink)
            g.box((0.13 * b, 0.09 * b, 0.015), (0.06 * b, sy * 0.5 * b, 0.01), ink)
    h = z + (0.4 if not sitting else 0.36) * b
    g.rod((0.2 * b, 0, z + 0.03 * b), (0.27 * b, 0, z + 0.2 * b), 0.05 * b, ink, 0.036 * b)
    g.rod((0.27 * b, 0, z + 0.19 * b), (0.27 * b, 0, h), 0.036 * b, ink, 0.032 * b)
    g.ball((0.3 * b, 0, h + 0.02 * b), 0.058 * b, ink, (1.3, 0.9, 0.95))
    for sy in (-0.032, 0.032):
        g.ball((0.29 * b, sy * b, h), 0.038 * b, WHITE, (0.8, 0.75, 1.1))
    g.rod((0.36 * b, 0, h + 0.01 * b), (0.45 * b, 0, h - 0.005 * b), 0.022 * b, ink, 0.01 * b)


def nest(s, x, y):
    """A ring of straw and down with eggs beside the bird."""
    g, r = Group(s, x, y), s.rnd
    for k in range(3):
        g.ring((0, 0, 0.03 + 0.035 * k), 0.36 - 0.02 * k, 0.05, [(0.45, 0.33, 0.14), (0.36, 0.26, 0.1), (0.55, 0.43, 0.2)][k], (0, 0, 0))
    for _ in range(26):
        a, q = r.uniform(0, math.tau), r.uniform(0.25, 0.42)
        c, d = q * math.cos(a), q * math.sin(a)
        g.rod((c - 0.12 * math.sin(a), d + 0.12 * math.cos(a), r.uniform(0.02, 0.13)), (c + 0.12 * math.sin(a), d - 0.12 * math.cos(a), r.uniform(0.02, 0.16)), 0.006, (0.6, 0.46, 0.2))
    for ex, ey in ((0.26, 0.1), (0.29, -0.03), (0.24, -0.16)):
        g.ball((ex, ey, 0.13), 0.045, (0.93, 0.9, 0.8), (1.3, 1, 1))


# --- machines -----------------------------------------------------------------------------------------------------
def rider_mower(s, x, y, turn=90, driver=True):
    """A ride-on lawn mower. With a driver it is cutting, and grass flies out at the side."""
    g, paintwork = Group(s, x, y, turn), (0.75, 0.12, 0.02)
    g.box((0.75, 0.55, 0.38), (0.55, 0, 0.62), paintwork)
    g.box((0.05, 0.45, 0.25), (0.94, 0, 0.62), BLACK)
    g.box((1.0, 0.5, 0.12), (-0.2, 0, 0.42), GREY)
    g.box((0.55, 1.15, 0.16), (0.05, 0, 0.2), paintwork)
    for sy in (-1, 1):
        g.rod((-0.55, sy * 0.34, 0.3), (-0.55, sy * 0.56, 0.3), 0.3, BLACK)
        g.rod((-0.55, sy * 0.55, 0.3), (-0.55, sy * 0.575, 0.3), 0.14, YELLOW)
        g.rod((0.75, sy * 0.36, 0.19), (0.75, sy * 0.52, 0.19), 0.19, BLACK)
        g.rod((0.75, sy * 0.51, 0.19), (0.75, sy * 0.53, 0.19), 0.09, YELLOW)
        g.box((0.6, 0.18, 0.05), (-0.55, sy * 0.44, 0.64), paintwork)
    g.box((0.42, 0.46, 0.1), (-0.5, 0, 0.68), BLACK)
    g.box((0.08, 0.46, 0.4), (-0.72, 0, 0.9), BLACK, (0, -10, 0))
    g.rod((0.2, 0, 0.75), (0.02, 0, 1.03), 0.025, BLACK)
    g.ring((0.02, 0, 1.03), 0.17, 0.018, BLACK, (0, -35, 0))
    if driver:
        c, d = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        person(_Raised(s, 0.24), x + 0.42 * c, y + 0.42 * d, turn, "chair", vest=True)
        g.ball((-0.43, 0, 1.64), 0.03, BLACK)
        r = s.rnd
        for k in range(110):
            a = r.random()
            at = (0.05 + r.uniform(-0.3, 0.3) * (0.4 + a), 0.6 + 0.75 * a, 0.12 + 0.3 * a * (1 - a) * 2 + r.uniform(-0.08, 0.14))
            g.ball((at[0], at[1], max(0.01, at[2])), r.uniform(0.012, 0.028), (0.1, 0.4, 0.05), (1.8, 0.5, 0.5))


def robot(s, x, y, turn=0):
    """Another small delivery robot, of nobody's make: a lidded box on six wheels with a flag."""
    g = Group(s, x, y, turn)
    g.box((0.66, 0.5, 0.26), (0, 0, 0.32), WHITE)
    g.box((0.7, 0.54, 0.1), (0, 0, 0.5), (0.0, 0.35, 0.38))
    g.box((0.6, 0.46, 0.06), (0, 0, 0.57), (0.0, 0.35, 0.38))
    g.box((0.02, 0.44, 0.13), (0.335, 0, 0.36), BLACK, rough=0.15)
    for sy in (-0.13, 0.13):
        g.ball((0.345, sy, 0.36), 0.035, (0.3, 0.8, 1), (0.4, 1, 1), glow=3)
        g.box((0.02, 0.08, 0.04), (0.335, sy * 1.5, 0.23), (1, 0.9, 0.7), glow=2)
    for wx in (-0.25, 0, 0.25):
        for sy in (-1, 1):
            g.rod((wx, 0.24 * sy, 0.11), (wx, 0.33 * sy, 0.11), 0.11, BLACK)
            g.rod((wx, 0.33 * sy, 0.11), (wx, 0.335 * sy, 0.11), 0.05, GREY)
    g.rod((-0.3, 0.2, 0.55), (-0.3, 0.2, 1.35), 0.008, BLACK)
    g.box((0.2, 0.006, 0.14), (-0.4, 0.2, 1.27), ORANGE)


# --- hazards ------------------------------------------------------------------------------------------------------
def burning_can(s, x, y, turn=0):
    """A litter bin on fire, with smoke."""
    g, r = Group(s, x, y, turn), s.rnd
    g.rod((0, 0, 0), (0, 0, 0.85), 0.27, (0.05, 0.2, 0.1), 0.3)
    g.rod((0, 0, 0.6), (0, 0, 0.86), 0.293, BLACK, 0.303)
    g.rod((0, 0, 0.84), (0, 0, 0.87), 0.28, (1, 0.25, 0.01), glow=4)
    for k in range(22):
        a, q = r.uniform(0, math.tau), r.uniform(0, 0.24)
        c, d, h = q * math.cos(a), q * math.sin(a), r.uniform(0.3, 0.75) * (1.2 - 2.2 * q)
        g.rod((c, d, 0.8), (c * 1.1 + r.uniform(-0.09, 0.09), d * 1.1 + r.uniform(-0.09, 0.09), 0.86 + h), r.uniform(0.05, 0.08), r.choice([(1, 0.06, 0.0), (1, 0.18, 0.0), (1, 0.42, 0.01)]), 0.004, glow=1.6)
    for k in range(26):
        t = k / 26
        g.ball((r.uniform(-0.1, 0.1) - 0.3 * t, r.uniform(-0.12, 0.12) + 0.55 * t * t, 1.4 + 1.6 * t), 0.13 + 0.22 * t, (0.09 + 0.12 * t,) * 3, rough=1.0)
    for k in range(14):
        a = r.uniform(0, math.tau)
        g.ball((0.45 * math.cos(a), 0.45 * math.sin(a), 0.02), r.uniform(0.02, 0.05), BLACK, (1, 1, 0.4))


def power_line_down(s, x, y, side=1):
    """A wooden power pole that broke off beside the walk (side 1: on the left). Its top and the wires lie across the walk, sparking."""
    g, r = Group(s, 0, 0), s.rnd

    def at(px, py, z):                                    # from cart's frame to this group's: it looks back at the cart
        return (-px, -py, z)
    foot, k = 2.35 * side, side
    g.rod(at(x + 0.9, foot, 0), at(x + 0.88, foot - 0.04 * k, 1.1), 0.13, BROWN, 0.12)
    for _ in range(7):
        g.rod(at(x + 0.88 + r.uniform(-0.08, 0.08), foot + r.uniform(-0.08, 0.08), 1.05), at(x + 0.88 + r.uniform(-0.1, 0.1), foot + r.uniform(-0.12, 0.12), 1.4), 0.035, (0.5, 0.33, 0.16), 0.004)
    g.rod(at(x + 0.9, foot - 0.1 * k, 1.12), at(x + 0.2, y - 0.1 * k, 0.12), 0.12, BROWN, 0.1)
    g.rod(at(x - 0.1, y + 0.45 * k, 0.12), at(x + 0.62, y - 0.05 * k, 0.75), 0.06, (0.3, 0.18, 0.08))
    for t in (0.08, 0.36, 0.64, 0.92):
        px, py, pz = x - 0.1 + 0.72 * t, y + 0.45 * k - 0.5 * k * t, 0.12 + 0.63 * t
        g.rod(at(px, py, pz + 0.05), at(px - 0.02, py, pz + 0.22), 0.045, (0.45, 0.6, 0.6), 0.03, rough=0.1)
    ends = []
    for q, (px, py, pz) in enumerate(((x - 0.05, y + 0.4 * k, 0.33), (x + 0.2, y + 0.25 * k, 0.55), (x + 0.4, y + 0.1 * k, 0.75))):
        pts = [(px, py, pz), (px - 0.1, py - 0.35 * k, 0.12)]
        for n in range(1, (7, 9, 11)[q]):
            pts.append((x + 0.1 + 0.22 * q + 0.2 * math.sin(n * 0.95 + q * 1.7), y - (0.25 + 0.21 * n) * k, 0.025))
        for a, b in zip(pts, pts[1:]):
            g.rod(at(*a), at(*b), 0.017, BLACK)
        ends.append(pts[-1])
    for ex, ey, _ in ends[:2]:
        g.ball(at(ex, ey, 0.05), 0.04, (0.7, 0.85, 1), glow=25)
        for _ in range(16):
            a, h, q = r.uniform(0, math.tau), r.uniform(0.1, 0.5), r.uniform(0.08, 0.32)
            g.rod(at(ex, ey, 0.04), at(ex + q * math.cos(a), ey + q * math.sin(a), h), 0.004, (1, 0.8, 0.35), glow=14)


def ice(s, x, y, long=2.8, wide=4.2):
    """Frozen water over the whole walk: glassy, pale blue, with white cracks and rims, and rows of icicle-like frost at the edge."""
    g, r = Group(s, x, y), s.rnd
    n = 34
    for k in range(n):
        px, py = r.uniform(-0.5, 0.5) * long * 0.82, (k + 0.5) / n * wide * 0.9 - wide * 0.45
        q = r.uniform(0.34, 0.6)
        g.ball((px, py, 0.0), q * 1.13, (0.9, 0.95, 1.0), (1.1, 1, 0.009), rough=0.5)
        g.ball((px, py, 0.003), q, (0.42, 0.62, 0.78), (1.1, 1, 0.014), rough=0.03)
    for _ in range(16):
        px, py, a = r.uniform(-0.42, 0.42) * long, r.uniform(-0.42, 0.42) * wide, r.uniform(0, math.tau)
        for _ in range(3):
            b = a + r.uniform(-0.7, 0.7)
            nx, ny = px + 0.22 * math.cos(b), py + 0.22 * math.sin(b)
            g.rod((px, py, 0.012), (nx, ny, 0.012), 0.004, WHITE)
            px, py = nx, ny


def salt_bucket(s, x, y):
    """A bucket of road salt with a scoop."""
    g = Group(s, x, y)
    g.rod((0, 0, 0), (0, 0, 0.36), 0.14, BLUE, 0.17)
    g.ball((0, 0, 0.35), 0.155, WHITE, (1, 1, 0.45))
    g.text("SALT", (0.165, 0, 0.2), 0.09, WHITE)


def trench(s, x, y, long=1.5, wide=4.4, heap=0.0):
    """A cable trench dug right across the walk: dark, with the far wall of earth showing, broken paving at the rim and a heap of soil at y=heap
    with a spade in it. x is the middle of the trench."""
    g, r = Group(s, x, y), s.rnd
    g.box((long, wide, 0.012), (0, 0, 0.012), (0.004, 0.003, 0.002), rough=1.0)
    g.box((long * 0.5, wide, 0.012), (-long * 0.25, 0, 0.015), (0.16, 0.075, 0.03), rough=1.0)
    g.box((long * 0.1, wide, 0.03), (-long * 0.52, 0, 0.012), (0.5, 0.49, 0.47))
    n = 30
    for k in range(n):
        yy = (k + 0.5) / n * wide - wide / 2
        g.box((r.uniform(0.06, 0.2), r.uniform(0.13, 0.17), 0.012), (long / 2 - r.uniform(0.0, 0.08), yy, 0.018), (0.5, 0.49, 0.47), (0, 0, r.uniform(-25, 25)))
        g.ball((r.uniform(-0.5, 0.0) * long, yy, 0.02), r.uniform(0.03, 0.06), (0.09, 0.045, 0.02), (1, 1, 0.4), rough=1.0)
    hx, hy = long / 2 + 0.45, -(heap - y)
    for _ in range(12):
        g.ball((hx + r.uniform(-0.2, 0.2), hy + r.uniform(-0.3, 0.3), 0), r.uniform(0.15, 0.32), (0.18, 0.095, 0.04), (1, 1, 1), rough=1.0)
    for _ in range(25):
        g.ball((hx + r.uniform(-0.4, 0.5), hy + r.uniform(-0.8, 0.8), 0.01), r.uniform(0.02, 0.06), (0.16, 0.085, 0.035), rough=1.0)
    g.rod((hx, hy + 0.1, 0.25), (hx - 0.15, hy + 0.35, 1.2), 0.02, (0.55, 0.38, 0.18))
    g.rod((hx - 0.15, hy + 0.27, 1.2), (hx - 0.15, hy + 0.43, 1.2), 0.02, BLACK)


# --- harmless things ----------------------------------------------------------------------------------------------
def sandwich_board(s, x, y, words, turn=0, rgb=WHITE, ink=BLUE):
    """A wooden A-board that advertises something."""
    g = Group(s, x, y, turn)
    for f in (1, -1):
        g.box((0.03, 0.7, 1.05), (f * 0.16, 0, 0.52), (0.35, 0.2, 0.08), (0, -9 * f, 0))
        g.box((0.03, 0.6, 0.9), (f * 0.175, 0, 0.53), rgb, (0, -9 * f, 0))
    o = g.text(words, (0.197, 0, 0.56), min(0.17, _fit(words, 0.62) * 1.25), ink)
    from mathutils import Matrix
    o.matrix_world = o.matrix_world @ Matrix.Rotation(math.radians(-9), 4, "X")
    for side, c in ((-1, YELLOW), (1, RED)):
        g.rod((0.09, side * 0.32, 1.02), (0.09, side * 0.36, 1.25), 0.004, BLACK)
        g.ball((0.09, side * 0.36, 1.36), 0.11, c, (1, 1, 1.2), rough=0.25)


def ploughed_snow(s, x, y, wide=1.8, h=0.55):
    """A ridge of snow that the plough left on the walk, with a dusting around it."""
    g, r = Group(s, x, y), s.rnd
    n = max(10, int(wide * 9))
    for k in range(n):
        yy = (k + 0.5) / n * wide - wide / 2
        q = r.uniform(0.6, 1.0) * h
        g.ball((r.uniform(-0.15, 0.15), yy, 0), q, (0.9, 0.93, 0.97), (0.9, 0.9, r.uniform(0.7, 1)), rough=0.9)
        g.ball((r.uniform(0.1, 0.45), yy, 0.0), r.uniform(0.08, 0.17), r.choice([(0.9, 0.93, 0.97), (0.7, 0.73, 0.77)]), rough=0.9)
        g.ball((r.uniform(-0.7, 0.7), yy, 0.0), r.uniform(0.25, 0.4), (0.92, 0.94, 0.97), (1, 1, 0.03), rough=0.9)
