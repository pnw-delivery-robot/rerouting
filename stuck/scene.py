"""What the cart's camera would see: the campus as tools/unity_look/build_all.py builds it, with props in front of the cart.
Needs `pip install bpy`. Camera as in params/cart.yaml: 640 x 360, 69 degrees, 0.445 m up, level.

    python -m stuck.scene known out_dir --campus DIR [--each N] [--only kind]"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

BEFORE_M = 2.5            # the second picture is from this far back: up close the low camera sees legs, not signs
LIGHT = {"day": ((215, 48), 3.2, 0.75), "dusk": ((262, 7), 0.7, 0.16), "night": ((262, 7), 0.0, 0.012)}


class Scene:
    def __init__(self, campus):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        hide = set()
        for g in ("ground", "buildings", "props", "landmarks"):
            f = Path(campus).resolve() / f"campus_{g}.glb"
            m = json.loads(f.with_name(f.stem + "_manifest.json").read_text())
            hide |= set(m.get("replaces_nodes", [])) | {n["name"] for n in m.get("nodes", []) if isinstance(n, dict) and not n.get("render", True)}
            bpy.ops.import_scene.gltf(filepath=str(f))
        for o in bpy.data.objects:
            if o.name.split(".")[0] in hide:
                o.hide_render = o.hide_viewport = True
        turn = bpy.data.objects.new("campus", None)
        sc = self.sc = bpy.context.scene
        sc.collection.objects.link(turn)
        for o in [o for o in bpy.data.objects if o.parent is None and o is not turn]:
            o.parent = turn
        turn.rotation_euler = (0, 0, math.pi)
        self.sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        self.cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        self.lamps = [bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "SPOT")) for _ in range(2)]
        for o in (self.sun, self.cam, *self.lamps):
            sc.collection.objects.link(o)
        for i in self.lamps:
            i.data.spot_size, i.data.energy, i.data.shadow_soft_size = math.radians(70), 60, 0.02
        sc.camera, self.cam.data.angle, self.cam.data.clip_end, self.cam.data.clip_start = self.cam, math.radians(69), 2000, 0.02
        sc.world = bpy.data.worlds.new("sky")
        sc.world.use_nodes = True
        sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", 20, True
        sc.render.use_persistent_data = True
        sc.view_settings.view_transform = "AgX"
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 360, 100
        sc.render.image_settings.file_format = "JPEG"
        sc.render.image_settings.quality = 90
        self.added = []

    def ground(self, x, y, z=0.0):
        """A point in front of the cart, on whatever ground is there."""
        e, n = self._world(x, y)
        return Vector((e, n, self.level[min(max(round(x * 2), 0), 30), min(max(round(y * 2), -12), 12)] + z))

    def _world(self, x, y):
        c, s = math.cos(self.heading), math.sin(self.heading)
        return self.at[0] + c * x - s * y, self.at[1] + s * x + c * y

    def _levels(self):
        """Ground heights on a half-metre grid, read before any prop is there, so that no prop stands on another."""
        d, self.level = bpy.context.view_layer.depsgraph, {}
        for i in range(31):
            for j in range(-12, 13):
                hit, p, *_ = self.sc.ray_cast(d, Vector((*self._world(i / 2, j / 2), self.z0 + 1.0)), Vector((0, 0, -1)), distance=2)
                self.level[i, j] = p.z if hit and abs(p.z - self.z0) < 0.4 else self.z0

    local = ground

    def shoot(self, place, light, props, rnd, path):
        for o in self.added:
            bpy.data.objects.remove(o, do_unlink=True)
        self.added, self.rnd = [], rnd
        self.at, self.heading, self.z0 = place[:2], math.radians(place[2]), 0.0
        (az, el), power, sky = LIGHT[light]
        az, el = math.radians(az), math.radians(el)
        self.sun.data.energy, self.sun.data.angle = power, 0.01
        self.sun.data.color = (1, 0.75, 0.5) if light == "dusk" else (1, 1, 1)
        self.sun.rotation_euler = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), -math.sin(el))).to_track_quat("-Z", "Y").to_euler()
        bg = self.sc.world.node_tree.nodes.get("Background") or self.sc.world.node_tree.nodes.new("ShaderNodeBackground")
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.50, 0.66, 0.90, 1), sky
        bpy.context.view_layer.update()
        hit, p, *_ = self.sc.ray_cast(bpy.context.view_layer.depsgraph, Vector((*self.at, 4)), Vector((0, 0, -1)), distance=8)
        self.z0 = p.z if hit else 0.0
        eye = Vector((*self.at, self.z0 + 0.445))
        ahead = Vector((math.cos(self.heading), math.sin(self.heading), 0))
        self.cam.location, self.cam.rotation_euler = eye, ahead.to_track_quat("-Z", "Y").to_euler()
        for i in self.lamps:
            i.hide_render = light == "day"
            i.rotation_euler = (ahead + Vector((0, 0, -0.09))).to_track_quat("-Z", "Y").to_euler()
        from stuck import props as P, props_unseen as U
        self._levels()
        for name, args, kw in props:
            getattr(P if hasattr(P, name) else U, name)(self, *args, **kw)
        for name, back in (("now", 0.0), ("before", BEFORE_M)):       # standing here, and a few seconds earlier
            self.cam.location = eye - ahead * back
            for i, side in zip(self.lamps, (-0.15, 0.15)):
                i.location = self.cam.location + Vector((-ahead.y * side, ahead.x * side, -0.03))
            self.sc.render.filepath = str(Path(f"{path}_{name}.jpg").resolve())
            bpy.ops.render.render(write_still=True)


def main():
    from stuck.cases import cases
    ap = argparse.ArgumentParser()
    ap.add_argument("which")
    ap.add_argument("out", type=Path)
    ap.add_argument("--campus", required=True)
    ap.add_argument("--only")
    ap.add_argument("--each", type=int)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    s = Scene(a.campus)
    for c in cases(a.which, a.each):
        f = a.out / c.id
        if Path(f"{f}_before.jpg").exists() or (a.only and a.only not in c.id):
            continue
        s.shoot(c.place, c.light, c.props, random.Random(c.id + "/look"), f)
        print(f, file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
