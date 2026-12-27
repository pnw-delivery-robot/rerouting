"""Things and people to put in front of the cart, built from simple shapes. Our own shapes only, nothing downloaded.

Every prop is a function (scene, x, y, turn=0, **options): x metres ahead of the camera, y metres to the left, turn in
degrees (0 = facing the cart). Heights are above the walk. Add a prop by writing one more function here."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

SKIN = [(0.9, 0.72, 0.58), (0.7, 0.5, 0.35), (0.38, 0.25, 0.17)]
CLOTHES = [(0.1, 0.15, 0.35), (0.5, 0.1, 0.12), (0.12, 0.3, 0.18), (0.6, 0.6, 0.62), (0.05, 0.05, 0.06), (0.75, 0.6, 0.2)]
ORANGE, WHITE, BLACK, GREY, RED, YELLOW = (1, 0.2, 0.01), (0.9, 0.9, 0.9), (0.02, 0.02, 0.02), (0.35, 0.35, 0.36), (0.75, 0.02, 0.02), (1, 0.72, 0.0)
BROWN, GREEN, BLUE, HIVIS = (0.22, 0.12, 0.05), (0.07, 0.25, 0.05), (0.02, 0.08, 0.5), (0.65, 1, 0.02)
_mats = {}


def paint(rgb, rough=0.7, glow=0.0, clear=0.0):
    key = (*rgb, rough, glow, clear)
    if key not in _mats or _mats[key].name not in bpy.data.materials:
        m = bpy.data.materials.new("p")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = glow
        b.inputs["Transmission Weight"].default_value = clear
        _mats[key] = m
    return _mats[key]


def _mesh(make, smooth=False):
    """A new object from a bmesh shape. Much faster than bpy.ops in a scene as big as the campus."""
    b, me = bmesh.new(), bpy.data.meshes.new("p")
    make(b)
    b.to_mesh(me)
    b.free()
    if smooth:
        me.shade_smooth()
    o = bpy.data.objects.new("p", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _torus(b, r, thick, n=28, k=8):
    v = [[b.verts.new(((r + thick * math.cos(j * math.tau / k)) * math.cos(i * math.tau / n), (r + thick * math.cos(j * math.tau / k))
                       * math.sin(i * math.tau / n), thick * math.sin(j * math.tau / k))) for j in range(k)] for i in range(n)]
    for i in range(n):
        for j in range(k):
            b.faces.new((v[i][j], v[(i + 1) % n][j], v[(i + 1) % n][(j + 1) % k], v[i][(j + 1) % k]))


class Group:
    """One prop: shapes in its own frame (x towards the way it faces, z up), put on the walk as a whole."""
    def __init__(self, scene, x, y, turn=0, z=0.0):
        self.s = scene
        self.m = Matrix.Translation(scene.ground(x, y, z)) @ Matrix.Rotation(math.radians(180 + turn) + scene.heading, 4, "Z")

    def _put(self, o, m, mat):
        o.matrix_world = self.m @ m
        o.data.materials.append(mat)
        self.s.added.append(o)
        return o

    def box(self, size, at, rgb, tilt=(0, 0, 0), **k):
        o = _mesh(lambda b: bmesh.ops.create_cube(b, size=1))
        m = Matrix.Translation(at) @ _euler(tilt) @ Matrix.Diagonal((*size, 1))
        return self._put(o, m, paint(rgb, **k))

    def rod(self, a, b, r, rgb, r2=None, **k):
        a, b = Vector(a), Vector(b)
        o = _mesh(lambda q: bmesh.ops.create_cone(q, cap_ends=True, segments=16, radius1=r, radius2=r if r2 is None else r2,
                                                  depth=(b - a).length), True)
        m = Matrix.Translation((a + b) / 2) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        return self._put(o, m, paint(rgb, **k))

    def ball(self, at, r, rgb, squash=(1, 1, 1), tilt=(0, 0, 0), **k):
        o = _mesh(lambda b: bmesh.ops.create_uvsphere(b, u_segments=20, v_segments=12, radius=1), True)
        return self._put(o, Matrix.Translation(at) @ _euler(tilt) @ Matrix.Diagonal((*(r * q for q in squash), 1)), paint(rgb, **k))

    def ring(self, at, r, thick, rgb, tilt=(90, 0, 0)):
        o = _mesh(lambda b: _torus(b, r, thick))
        return self._put(o, Matrix.Translation(at) @ _euler(tilt), paint(rgb))

    def text(self, words, at, height, rgb=BLACK):
        """Letters standing upright, readable from the way the prop faces. \\n starts a new line."""
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.size, c.align_x, c.align_y, c.extrude = words, height, "CENTER", "CENTER", 0.001
        o = bpy.data.objects.new("t", c)
        bpy.context.scene.collection.objects.link(o)
        return self._put(o, Matrix.Translation(at) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"), paint(rgb))


def _fit(words, wide):
    """Letter height so that the longest line fits on a board this wide."""
    return min(0.12, 0.9 * wide / (0.62 * max(map(len, words.split("\n")))))


def _euler(t):
    return Matrix.Rotation(math.radians(t[2]), 4, "Z") @ Matrix.Rotation(math.radians(t[1]), 4, "Y") @ Matrix.Rotation(math.radians(t[0]), 4, "X")


# --- people and animals -----------------------------------------------------------------------------------------
def person(s, x, y, turn=0, pose="stand", shirt=None, trousers=None, vest=False, helmet=False, height=1.7, bag=False):
    """pose: stand, walk, hand (one arm out, palm towards the way it faces), sit (on the ground), lie, kneel, chair (seated at 0.5 m)"""
    r, h = s.rnd, height / 1.7
    skin, top = r.choice(SKIN), shirt or r.choice(CLOTHES)
    legs, hair = trousers or r.choice(CLOTHES[:5]), r.choice([BLACK, BROWN, (0.5, 0.35, 0.15)])
    top = HIVIS if vest else top
    g = Group(s, x, y, turn)
    if pose == "lie":
        g.m = g.m @ Matrix.Translation((0, 0.85 * h, 0.14)) @ Matrix.Rotation(math.radians(90), 4, "X")
    hip = {"sit": 0.12, "kneel": 0.45, "chair": 0.55}.get(pose, 0.9) * h
    step = 0.28 * h if pose == "walk" else 0.02
    for side in (-1, 1):
        hy = 0.1 * side * h
        if pose in ("sit", "chair"):
            knee, foot = (0.42 * h, hy, hip + (0.25 if pose == "sit" else 0)), (0.75 * h if pose == "sit" else 0.45 * h, hy, 0.05)
        elif pose == "kneel":
            knee, foot = (0.25 * h if side > 0 else 0.05, hy, 0.45 * h if side > 0 else 0.06), (0.25 * h if side > 0 else -0.4 * h, hy, 0.05)
        else:
            knee, foot = (step * side * 0.6 + 0.02, hy, 0.48 * h), (step * side, hy, 0.06)
        g.rod((0, hy, hip), knee, 0.075 * h, legs, 0.06 * h)
        g.rod(knee, foot, 0.055 * h, legs, 0.042 * h)
        g.box((0.25 * h, 0.09 * h, 0.08), (foot[0] + 0.06, foot[1], 0.04), BLACK if r.random() < 0.6 else WHITE)
        sh = (0, 0.2 * side * h, hip + 0.5 * h)
        if pose == "hand" and side > 0:
            el, ha = (0.28 * h, 0.2 * h, hip + 0.45 * h), (0.5 * h, 0.16 * h, hip + 0.55 * h)
        elif pose == "kneel":
            el, ha = (0.2 * h, 0.2 * side * h, hip + 0.28 * h), (0.42 * h, 0.12 * side * h, hip + 0.12 * h)
        else:
            sw = -step * side
            el, ha = (sw * 0.5, 0.25 * side * h, hip + 0.24 * h), (sw + 0.05, 0.25 * side * h, hip + 0.0)
        g.rod(sh, el, 0.05 * h, top, 0.042 * h)
        g.rod(el, ha, 0.038 * h, skin, 0.032 * h)
        g.ball(ha, 0.05 * h, skin)
    g.ball((0, 0, hip + 0.3 * h), 0.3 * h, top, (0.42, 0.66, 1))
    g.ball((0, 0, hip + 0.02), 0.15 * h, legs, (0.8, 1.05, 0.7))
    if vest:
        for side in (-1, 1):
            g.rod((0.125 * h, 0.09 * side * h, hip + 0.12 * h), (0.1 * h, 0.09 * side * h, hip + 0.5 * h), 0.018, (0.8, 0.8, 0.8))
    g.rod((0, 0, hip + 0.52 * h), (0, 0, hip + 0.66 * h), 0.05 * h, skin)
    g.ball((0.01, 0, hip + 0.74 * h), 0.11 * h, skin, (1, 0.85, 1.15))
    g.ball((-0.025, 0, hip + 0.78 * h), 0.118 * h, YELLOW if helmet else hair, (1, 0.92, 1.05))
    if bag:
        g.ball((-0.2 * h, 0, hip + 0.3 * h), 0.2 * h, r.choice(CLOTHES), (0.55, 0.8, 1.1))
    return g


def wheelchair(s, x, y, turn=0):
    """Somebody sitting in a wheelchair."""
    g = Group(s, x, y, turn)
    for side in (-1, 1):
        g.ring((-0.05, 0.3 * side, 0.31), 0.29, 0.02, BLACK)
        g.ring((0.4, 0.24 * side, 0.08), 0.06, 0.02, BLACK)
        g.rod((-0.2, 0.24 * side, 0.45), (-0.25, 0.24 * side, 0.95), 0.015, GREY)
    g.box((0.45, 0.46, 0.05), (0, 0, 0.47), BLACK)
    g.box((0.04, 0.46, 0.42), (-0.22, 0, 0.72), BLACK)
    person(s, x, y, turn, "chair")


def dog(s, x, y, turn=0, rgb=(0.35, 0.2, 0.08), big=1.0):
    g = Group(s, x, y, turn)
    b = big
    g.ball((0, 0, 0.45 * b), 0.3 * b, rgb, (1.1, 0.45, 0.5))
    for sx in (-0.22, 0.22):
        for sy in (-0.08, 0.08):
            g.rod((sx * b, sy * b, 0.42 * b), (sx * b, sy * b, 0), 0.035 * b, rgb)
    g.rod((0.25 * b, 0, 0.5 * b), (0.38 * b, 0, 0.68 * b), 0.08 * b, rgb)
    g.ball((0.42 * b, 0, 0.72 * b), 0.11 * b, rgb, (1.1, 0.9, 0.95))
    g.ball((0.54 * b, 0, 0.68 * b), 0.055 * b, rgb, (1.4, 0.9, 0.9))
    g.ball((0.61 * b, 0, 0.7 * b), 0.02 * b, BLACK)
    for sy in (-0.07, 0.07):
        g.ball((0.38 * b, sy * b, 0.81 * b), 0.05 * b, (rgb[0] * 0.5, rgb[1] * 0.5, rgb[2] * 0.5), (0.5, 0.6, 1.2))
    g.rod((-0.3 * b, 0, 0.5 * b), (-0.5 * b, 0, 0.72 * b), 0.025 * b, rgb, 0.012 * b)


def line(s, a, b, r=0.012, rgb=RED, sag=0.0):
    """A leash, rope, cable or hose between two points (x, y, height)."""
    g = Group(s, 0, 0)
    pts = [Vector(s.local(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * 4 * t * (1 - t))) for t in (0, 0.25, 0.5, 0.75, 1)]
    inv = g.m.inverted()
    for p, q in zip(pts, pts[1:]):
        g.rod(inv @ p, inv @ q, r, rgb)


# --- things on the walk -----------------------------------------------------------------------------------------
def cone(s, x, y, turn=0, h=0.7):
    g = Group(s, x, y, turn)
    g.box((0.36, 0.36, 0.03), (0, 0, 0.015), ORANGE)
    g.rod((0, 0, 0.03), (0, 0, h), 0.13, ORANGE, 0.03)
    g.rod((0, 0, h * 0.55), (0, 0, h * 0.75), 0.078, WHITE, 0.056)


def tape(s, a, b, words=True):
    """Yellow caution tape from (x, y) to (x, y), at 0.8 m."""
    (ax, ay), (bx, by) = a, b
    n = math.dist(a, b)
    turn = math.degrees(math.atan2(by - ay, bx - ax)) - 90
    g = Group(s, (ax + bx) / 2, (ay + by) / 2, turn)
    g.box((0.004, n, 0.08), (0, 0, 0.8), YELLOW)
    if words:
        for k in range(max(1, int(n / 0.9))):
            for f, t in ((0.004, 0), (-0.004, 180)):
                o = g.text("CAUTION", (f, (k + 0.5) * 0.9 - n / 2, 0.8), 0.07)
                if t:
                    o.matrix_world = o.matrix_world @ Matrix.Rotation(math.pi, 4, "Y")


def barricade(s, x, y, turn=0, wide=1.2, words=None):
    """Striped board on two feet, with a sign when words are given."""
    g = Group(s, x, y, turn)
    for side in (-1, 1):
        g.box((0.5, 0.05, 0.05), (0, side * wide * 0.42, 0.025), GREY)
        g.box((0.05, 0.05, 1.0), (0, side * wide * 0.42, 0.5), WHITE)
    for z in (0.45, 0.85):
        g.box((0.03, wide, 0.2), (0.03, 0, z), WHITE)
        for k in range(int(wide / 0.24)):
            g.box((0.004, 0.09, 0.19), (0.047, -wide / 2 + 0.12 + k * 0.24, z), ORANGE)
    if words:
        g.box((0.02, 0.75, 0.45), (0.05, 0, 1.2), WHITE)
        g.text(words, (0.064, 0, 1.2), _fit(words, 0.75))


def sign(s, x, y, words, turn=0, rgb=YELLOW, h=0.75, ink=BLACK):
    """A folding sign on the ground."""
    g = Group(s, x, y, turn)
    g.box((0.02, 0.5, h), (0.1, 0, h / 2), rgb, (0, -8, 0))
    g.box((0.02, 0.5, h), (-0.1, 0, h / 2), rgb, (0, 8, 0))
    o = g.text(words, (0.122, 0, h * 0.58), _fit(words, 0.5), ink)
    o.matrix_world = o.matrix_world @ Matrix.Rotation(math.radians(-8), 4, "X")


def trash_can(s, x, y, turn=0, fallen=False):
    g = Group(s, x, y, turn)
    a, b = ((0, -0.45, 0.3), (0, 0.45, 0.3)) if fallen else ((0, 0, 0), (0, 0, 0.95))
    g.rod(a, b, 0.27, (0.05, 0.2, 0.1), 0.3)
    if not fallen:
        g.ball((0, 0, 0.95), 0.3, BLACK, (1, 1, 0.45))
    else:
        for k in range(6):
            g.ball((s.rnd.uniform(-0.3, 0.4), s.rnd.uniform(0.5, 1.0), 0.05), 0.07, s.rnd.choice(CLOTHES + [WHITE]))


def bicycle(s, x, y, turn=90, lying=False):
    g = Group(s, x, y, turn)
    if lying:
        g.m = g.m @ Matrix.Translation((0, 0, 0.1)) @ Matrix.Rotation(math.radians(82), 4, "X")
    rgb = s.rnd.choice([RED, BLUE, BLACK, (0.1, 0.5, 0.5)])
    for wx in (-0.52, 0.52):
        g.ring((wx, 0, 0.34), 0.32, 0.02, BLACK)
        for k in range(6):
            c, d = 0.31 * math.cos(k * math.pi / 6), 0.31 * math.sin(k * math.pi / 6)
            g.rod((wx - c, 0, 0.34 - d), (wx + c, 0, 0.34 + d), 0.003, GREY)
    for a, b in (((-0.52, 0, 0.34), (-0.05, 0, 0.3)), ((-0.05, 0, 0.3), (-0.2, 0, 0.8)), ((-0.05, 0, 0.3), (0.36, 0, 0.72)),
                 ((-0.18, 0, 0.72), (0.36, 0, 0.78)), ((-0.52, 0, 0.34), (-0.18, 0, 0.72)), ((0.52, 0, 0.34), (0.34, 0, 0.95))):
        g.rod(a, b, 0.018, rgb)
    g.rod((0.34, -0.28, 0.97), (0.34, 0.28, 0.97), 0.014, BLACK)
    g.box((0.26, 0.13, 0.06), (-0.22, 0, 0.88), BLACK)


def scooter(s, x, y, turn=90, lying=True):
    g = Group(s, x, y, turn)
    if lying:
        g.m = g.m @ Matrix.Translation((0, 0, 0.08)) @ Matrix.Rotation(math.radians(84), 4, "X")
    g.box((0.8, 0.16, 0.06), (0, 0, 0.12), s.rnd.choice([GREEN, BLACK, (0.1, 0.5, 0.5)]))
    for wx in (-0.48, 0.5):
        g.rod((wx, -0.03, 0.11), (wx, 0.03, 0.11), 0.11, BLACK)
    g.rod((0.46, 0, 0.15), (0.38, 0, 1.1), 0.025, GREY)
    g.rod((0.38, -0.25, 1.1), (0.38, 0.25, 1.1), 0.018, BLACK)


def carton(s, x, y, turn=15, size=0.45):
    g = Group(s, x, y, turn)
    g.box((size, size * 1.2, size * 0.8), (0, 0, size * 0.4), (0.5, 0.33, 0.17))
    g.box((size * 1.01, 0.05, size * 0.805), (0, 0, size * 0.4), (0.65, 0.5, 0.3))


def branch(s, x, y, turn=0, wide=3.2):
    """A broken branch lying across the walk."""
    g, r = Group(s, x, y, turn), s.rnd
    g.rod((0, -wide / 2, 0.12), (0.1, wide / 2, 0.2), 0.09, BROWN, 0.04)
    for k in range(9):
        y0 = -wide / 2 + wide * (k + 0.5) / 9
        tip = (r.uniform(-0.7, 0.7), y0 + r.uniform(0.1, 0.6), r.uniform(0.3, 0.9))
        g.rod((0.05, y0, 0.16), tip, 0.03, BROWN, 0.01)
        for _ in range(5):
            g.ball([c + r.uniform(-0.18, 0.18) for c in tip], r.uniform(0.08, 0.17), GREEN, (1, 1, 0.5))


def patch(s, x, y, long=2.0, wide=1.6, rgb=(0.12, 0.12, 0.13), rough=0.12, turn=0):
    """A flat area on the walk: wet concrete, water, ice, a spill."""
    Group(s, x, y, turn).box((long, wide, 0.012), (0, 0, 0.008), rgb, rough=rough)


def van(s, x, y, turn=90, rgb=(0.32, 0.17, 0.06), words=None, long=5.2, lights=None, door_open=False):
    """A delivery van or, with lights=(RED, BLUE) and words, an emergency vehicle. turn=90: across the walk."""
    g = Group(s, x, y, turn)
    g.box((long * 0.72, 2.0, 2.1), (-long * 0.14, 0, 1.45), rgb)
    g.box((long * 0.28, 1.95, 1.3), (long * 0.36, 0, 1.0), rgb)
    g.box((long * 0.1, 1.7, 0.6), (long * 0.29, 0, 1.9), BLACK, (0, 30, 0), rough=0.1)
    for sy in (-1, 1):
        g.box((long * 0.13, 0.02, 0.5), (long * 0.33, 0.985 * sy, 1.45), BLACK, rough=0.1)
        for wx in (-0.3, 0.33):
            g.rod((wx * long, 0.8 * sy, 0.38), (wx * long, 1.01 * sy, 0.38), 0.38, BLACK)
        if words:
            o = g.text(words, (-long * 0.14, 1.012 * sy, 1.7), 0.45, WHITE if sum(rgb) < 1.5 else RED)
            o.matrix_world = o.matrix_world @ Matrix.Rotation(math.radians(90 * sy), 4, "Y")
    if lights:
        for k, c in enumerate(lights):
            g.box((0.3, 0.5, 0.16), (long * 0.2, -0.35 + 0.7 * k, 2.58), c, glow=6)
    if door_open:
        g.box((0.05, 1.8, 1.8), (-long * 0.505, 0, 1.4), BLACK)


def bollard(s, x, y, turn=0, h=0.95):
    g = Group(s, x, y, turn)
    g.rod((0, 0, 0), (0, 0, h), 0.08, YELLOW)
    g.ball((0, 0, h), 0.08, YELLOW)


def bench(s, x, y, turn=0):
    g = Group(s, x, y, turn)
    for k in range(4):
        g.box((0.09, 1.6, 0.04), (-0.15 + 0.11 * k, 0, 0.45), (0.35, 0.2, 0.08))
    for k in range(3):
        g.box((0.03, 1.6, 0.09), (-0.24, 0, 0.58 + 0.13 * k), (0.35, 0.2, 0.08))
    for sy in (-0.65, 0.65):
        g.box((0.45, 0.05, 0.45), (0, sy, 0.22), BLACK)


def table(s, x, y, turn=0, words=None, rgb=(0.02, 0.08, 0.5)):
    """A folding table with a cloth, as for a club stand."""
    g = Group(s, x, y, turn)
    g.box((0.75, 1.8, 0.74), (0, 0, 0.37), rgb)
    if words:
        g.text(words, (0.38, 0, 0.45), 0.2, WHITE)
    for k in range(4):
        g.box((0.2, 0.15, 0.04), (0.1, -0.6 + 0.4 * k, 0.76), WHITE)


def snow_pile(s, x, y, wide=2.0, h=0.6):
    g, r = Group(s, x, y), s.rnd
    for _ in range(9):
        g.ball((r.uniform(-0.4, 0.4), r.uniform(-wide / 2, wide / 2), 0), r.uniform(0.6, 1.0) * h, (0.92, 0.94, 0.97), (1.1, 1.3, r.uniform(0.6, 1)))


def ball_toy(s, x, y, rgb=RED, r=0.13):
    Group(s, x, y).ball((0, 0, r), r, rgb)
